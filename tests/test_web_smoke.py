"""The empty-key boundary smoke: the real launcher (`python -m app.web`) as its own process, with
absolute paths, a blank 0600 settings file and a clean environment, read over a real socket.

Reads work without keys; a milestone-1 question that reaches the shortlist is refused with 503
configuration_required before any provider call; a question that matches nothing is a free NONE.
A provider key planted in the parent environment must not reach the backend.
"""

import http.client
import json
import os
import select
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from uuid import uuid4

from tests.test_web import make_static

ROOT = Path(__file__).resolve().parent.parent
FIRST_SIGNAL = ROOT / "evals" / "first_signal.jsonl"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class EmptyKeySmoke(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        settings = root / "settings.env"
        settings.write_text("")
        settings.chmod(0o600)
        self.port = free_port()
        argv = [
            sys.executable, "-m", "app.web", "--mode", "team",
            "--data-dir", str(root / "data"),
            "--settings", str(settings),
            "--roster", str(ROOT / "roster.example.json"),
            "--static", str(make_static(root)),
            "--port", str(self.port),
        ]  # fmt: skip
        # Clean: only what the interpreter needs, plus a planted key the launcher must clear.
        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": str(root),
            "ANTHROPIC_API_KEY": "planted-must-be-cleared",
            "TYPESAFE_API_KEY": "planted-must-be-cleared",
        }
        self.proc = subprocess.Popen(
            argv, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE
        )
        self.addCleanup(self.stop)
        deadline = time.monotonic() + 30
        line = b""
        while time.monotonic() < deadline and b"\n" not in line:
            if select.select([self.proc.stdout], [], [], 0.5)[0]:
                line += self.proc.stdout.read1(256)
            if self.proc.poll() is not None:
                break
        self.assertIn(
            b"on http://127.0.0.1:",
            line,
            self.proc.stderr.read1(4096) if self.proc.poll() is not None else line,
        )
        # The banner prints before uvicorn binds: retry the first connection briefly.
        while True:
            try:
                page = self.request("GET", "/", auth=False)
                break
            except ConnectionRefusedError:
                if time.monotonic() > deadline or self.proc.poll() is not None:
                    raise
                time.sleep(0.1)
        self.assertEqual(page[0], 200)
        token = (
            page[1]
            .decode()
            .split('name="shoptalk-token" content="', 1)[1]
            .split('"', 1)[0]
        )
        self.headers = {"Authorization": f"Bearer {token}", "X-ShopTalk": "1"}

    def stop(self):
        self.proc.terminate()
        try:
            self.proc.wait(10)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        self.proc.stdout.close()
        self.proc.stderr.close()

    def request(self, method, path, body=None, auth=True):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=15)
        try:
            headers = {
                "Host": f"127.0.0.1:{self.port}",
                **(self.headers if auth else {}),
            }
            data = None
            if body is not None:
                data = json.dumps(body).encode()
                headers["Content-Type"] = "application/json"
            conn.request(method, path, body=data, headers=headers)
            response = conn.getresponse()
            return response.status, response.read()
        finally:
            conn.close()

    def ask(self, text):
        status, raw = self.request(
            "POST",
            "/api/ask",
            {"request_id": str(uuid4()), "text": text, "vehicle": None, "job": None},
        )
        return status, json.loads(raw)

    def test_reads_then_refusal_then_free_none(self):
        status, raw = self.request("GET", "/api/health")
        self.assertEqual(status, 200)
        health = json.loads(raw)
        # The planted keys were cleared: nothing is configured.
        self.assertEqual(
            {k: v["configured"] for k, v in health["providers"].items()},
            {"jev": False, "claude": False},
        )
        status, raw = self.request("GET", "/api/docs")
        self.assertEqual(status, 200)
        self.assertGreater(len(json.loads(raw)["documents"]), 10)
        status, raw = self.request("GET", "/api/board/posts")
        self.assertEqual((status, json.loads(raw)), (200, {"posts": []}))

        rows = [
            json.loads(line)
            for line in FIRST_SIGNAL.read_text().splitlines()
            if line.strip()
        ]
        c01 = next(r for r in rows if r["id"] == "c01")
        status, body = self.ask(c01["text"])
        self.assertEqual(status, 503)
        self.assertEqual(body["error"]["code"], "configuration_required")

        status, body = self.ask("weather zeppelin radar")
        self.assertEqual(status, 200)
        self.assertEqual(
            (body["verdict"], body["usage"], body["error"]), ("NONE", [], None)
        )

        status, _ = self.request("GET", "/api/health", auth=False)
        self.assertEqual(status, 401)


if __name__ == "__main__":
    unittest.main()
