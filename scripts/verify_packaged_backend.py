"""Offline outside-checkout smoke for a complete, read-only onedir install."""

import argparse
import json
import os
import select
import socket
import sqlite3
import struct
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from contextlib import closing
from pathlib import Path
from uuid import uuid4


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument(
        "--model-path",
        type=Path,
        help="Optional already-provisioned base.en; synthetic PCM only",
    )
    args = parser.parse_args()
    executable = args.executable.resolve(strict=True)
    if os.access(executable.parent, os.W_OK):
        parser.error("install directory must be read-only for this verification")
    token = os.urandom(32).hex()
    with tempfile.TemporaryDirectory(prefix="delightfully-packaged-") as directory:
        cwd = Path(directory)
        (cwd / ".env").write_text("TYPESAFE_API_KEY=must-not-be-loaded\n")
        (cwd / "data").mkdir()
        (cwd / "data" / "unrelated.db").write_bytes(b"preserve-unrelated")
        env = {
            "PATH": "/nonexistent",
            "HOME": directory,
            "LANG": "C.UTF-8",
            "PYTHONHOME": "/nonexistent",
        }
        command = [str(executable), "--data-dir", str(cwd / "data")]
        if args.model_path is not None:
            command.extend(["--model-path", str(args.model_path.resolve(strict=True))])
        process = subprocess.Popen(
            command,
            cwd=cwd,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            assert (
                process.stdin is not None
                and process.stdout is not None
                and process.stderr is not None
            )
            process.stdin.write(
                json.dumps({"protocol_version": 2, "token": token}) + "\n"
            )
            process.stdin.flush()
            if not select.select([process.stdout], [], [], 20)[0]:
                raise AssertionError("packaged readiness timed out")
            line = process.stdout.readline()
            if not line:
                raise AssertionError(
                    "packaged startup failed: " + process.stderr.read()
                )
            ready = json.loads(line)
            assert set(ready) == {"event", "protocol_version", "port"}
            assert ready["event"] == "ready" and ready["protocol_version"] == 2
            port = ready["port"]
            assert type(port) is int and 0 < port <= 65535
            base = f"http://127.0.0.1:{port}"
            with socket.create_connection(("127.0.0.1", port), timeout=3):
                pass

            def call(path, *, auth=True, body=None):
                headers = {"Authorization": f"Bearer {token}"} if auth else {}
                if body is not None:
                    headers["Content-Type"] = "application/json"
                request = urllib.request.Request(
                    base + path,
                    headers=headers,
                    data=json.dumps(body).encode() if body is not None else None,
                )
                try:
                    with urllib.request.urlopen(request, timeout=3) as response:
                        return response.status, json.load(response)
                except urllib.error.HTTPError as error:
                    with error:
                        return error.code, json.load(error)

            assert call("/healthz", auth=False)[0] == 401
            status, health = call("/healthz")
            assert status == 200 and health["protocol_version"] == 2
            assert health["index_ready"]
            assert health["voice"]["available"] is (args.model_path is not None)
            assert not health["providers"]["jev"]["configured"]
            assert health["operations"]["ask"] and health["operations"]["transcribe"]
            none_id = str(uuid4())
            status, result = call(
                "/ask", body={"request_id": none_id, "text": "weather zeppelin"}
            )
            assert (
                status == 200 and result["verdict"] == "NONE" and result["usage"] == []
            )
            status, result = call(
                "/ask",
                body={
                    "request_id": str(uuid4()),
                    "text": "rear caliper bracket torque on the Tarn sedan",
                },
            )
            assert status == 503 and result["error"]["code"] == "configuration_required"
            pcm = b"\x00\x40" * 16000
            wav = (
                struct.pack(
                    "<4sI4s4sIHHIIHH4sI",
                    b"RIFF",
                    36 + len(pcm),
                    b"WAVE",
                    b"fmt ",
                    16,
                    1,
                    1,
                    16000,
                    32000,
                    2,
                    16,
                    b"data",
                    len(pcm),
                )
                + pcm
            )
            boundary = "delightfully-smoke"
            voice_id = uuid4()
            multipart = (
                f'--{boundary}\r\nContent-Disposition: form-data; name="request_id"\r\n\r\n{voice_id}\r\n--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="synthetic.wav"\r\nContent-Type: audio/wav\r\n\r\n'.encode()
                + wav
                + f"\r\n--{boundary}--\r\n".encode()
            )
            voice_results = []
            for attempt in range(2 if args.model_path is not None else 1):
                if attempt:
                    previous = voice_id
                    voice_id = uuid4()
                    multipart = multipart.replace(
                        str(previous).encode(), str(voice_id).encode()
                    )
                request = urllib.request.Request(
                    base + "/transcribe",
                    data=multipart,
                    headers={
                        "Authorization": f"Bearer {token}",
                        "Content-Type": f"multipart/form-data; boundary={boundary}",
                    },
                )
                t = time.monotonic()
                try:
                    with urllib.request.urlopen(request, timeout=35) as reply:
                        code, voice = reply.status, json.load(reply)
                except urllib.error.HTTPError as error:
                    with error:
                        code, voice = error.code, json.load(error)
                if args.model_path is None:
                    assert (
                        code == 503
                        and voice["error"]["code"] == "configuration_required"
                    )
                else:
                    assert code in (200, 422), (
                        "Native packaged voice setup/runtime failed"
                    )
                    if code == 200:
                        assert voice["heard"].strip()
                    else:
                        assert voice["error"]["code"] == "invalid_input"
                voice_results.append(
                    {
                        "status": code,
                        "heard_characters": len(voice.get("heard", "")),
                        "elapsed_ms": round((time.monotonic() - t) * 1000, 1),
                    }
                )
            assert call("/cancel", body={"request_id": none_id}) == (
                200,
                {"request_id": none_id, "cancelled": False},
            )  # A completed, previously uncancelled UUID is not reserved again.
            request_id = str(uuid4())
            for _ in range(2):
                assert call("/cancel", body={"request_id": request_id}) == (
                    200,
                    {"request_id": request_id, "cancelled": True},
                )
            status, result = call(
                "/ask",
                body={
                    "request_id": request_id,
                    "text": "rear bracket torque on the Tarn sedan",
                },
            )
            assert status == 200 and result["verdict"] == "ERROR"
            assert result["cancelled"] and result["error"]["code"] == "cancelled"
            assert result["usage"] == []
            assert call("/cancel", body={"request_id": request_id})[1]["cancelled"]
            process.stdin.close()
            assert process.wait(timeout=8) == 0
            assert process.stdout.read() == ""
            stderr = process.stderr.read()
            assert token not in stderr and "must-not-be-loaded" not in stderr
            try:
                socket.create_connection(("127.0.0.1", port), timeout=1).close()
            except OSError:
                pass
            else:
                raise AssertionError("socket remained available after parent EOF")
            assert (cwd / "data" / "unrelated.db").read_bytes() == b"preserve-unrelated"
            assert {p.name for p in (cwd / "data").iterdir()} == {
                "index.sqlite3",
                "requests.sqlite3",
                "unrelated.db",
            }
            with closing(sqlite3.connect(cwd / "data" / "requests.sqlite3")) as conn:
                rows = conn.execute("select metadata from requests").fetchall()
            assert len(rows) == (5 if args.model_path is not None else 4)
            assert all(
                "weather zeppelin" not in row[0] and "synthetic.wav" not in row[0]
                for row in rows
            )
            print(
                json.dumps(
                    {
                        "executable": str(executable),
                        "read_only_install": True,
                        "unrelated_cwd": True,
                        "system_python_unavailable": True,
                        "health_authenticated": True,
                        "unauthorized_rejected": True,
                        "index_ready": True,
                        "no_candidate_none": True,
                        "missing_credentials_explicit": True,
                        "missing_voice_model_explicit": args.model_path is None,
                        "synthetic_voice_results": voice_results,
                        "human_speech_verified": False,
                        "cancel_idempotent": True,
                        "pending_cancel_survives_registration": True,
                        "completed_uncancelled_id_not_reserved": True,
                        "parent_eof_exit": True,
                        "stdout_ready_only": True,
                        "no_implicit_dotenv": True,
                        "metadata_only_logs": True,
                        "unrelated_database_preserved": True,
                    }
                )
            )
        finally:
            if process.poll() is None:
                process.kill()
            process.wait(timeout=10)
            for pipe in (process.stdin, process.stdout, process.stderr):
                if pipe is not None and not pipe.closed:
                    pipe.close()


if __name__ == "__main__":
    main()
