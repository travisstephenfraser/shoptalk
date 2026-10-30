import json
import os
import select
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from app.paths import DataPaths, resource_path

ROOT = Path(__file__).resolve().parent.parent
TOKEN = "c" * 64


def ready_line(process, timeout=15):
    if not select.select([process.stdout], [], [], timeout)[0]:
        raise AssertionError("sidecar did not emit readiness")
    return process.stdout.readline()


class ResourcePathsTests(unittest.TestCase):
    def test_resources_do_not_depend_on_working_directory_and_traversal_is_rejected(
        self,
    ):
        self.assertEqual(resource_path("corpus").resolve(), ROOT / "corpus")
        for missing in ("missing-resource", "../README.md", "/etc/passwd"):
            with self.assertRaises(FileNotFoundError):
                resource_path(missing)

    def test_data_paths_are_explicit_and_do_not_rebuild_unrelated_db(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            existing = root / "unrelated.db"
            existing.write_bytes(b"preserve")
            paths = DataPaths.create(root)
            self.assertNotEqual(paths.index, paths.logs)
            self.assertEqual(existing.read_bytes(), b"preserve")
        with self.assertRaises(ValueError):
            DataPaths.create(Path("relative"))


class SidecarLifecycleTests(unittest.TestCase):
    def launch(self, directory, bootstrap, extra_args=()):
        env = {
            k: v
            for k, v in os.environ.items()
            if k
            not in (
                "TYPESAFE_API_KEY",
                "ANTHROPIC_API_KEY",
                "OPENROUTER_API_KEY",
                "JEV_PROVIDER",
                "CLAUDE_PROVIDER",
            )
        }
        env["PYTHONPATH"] = str(ROOT)
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "app",
                "--data-dir",
                str(Path(directory) / "data"),
                *extra_args,
            ],
            cwd=directory,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        self.addCleanup(self.cleanup_process, process)
        assert process.stdin is not None
        if bootstrap is not None:
            process.stdin.write(json.dumps(bootstrap) + "\n")
            process.stdin.flush()
        return process

    @staticmethod
    def cleanup_process(process):
        if process.poll() is None:
            process.kill()
        process.wait(timeout=10)
        for pipe in (process.stdin, process.stdout, process.stderr):
            if pipe and not pipe.closed:
                pipe.close()

    def test_unrelated_cwd_auth_health_only_stdout_and_parent_eof(self):
        with tempfile.TemporaryDirectory() as d:
            # A cwd .env must never affect packaged/session configuration.
            (Path(d) / ".env").write_text("TYPESAFE_API_KEY=must-not-be-loaded\n")
            process = self.launch(d, {"protocol_version": 1, "token": TOKEN})
            ready = json.loads(ready_line(process))
            self.assertEqual(set(ready), {"event", "protocol_version", "port"})
            self.assertEqual(ready["event"], "ready")
            self.assertEqual(ready["protocol_version"], 1)
            self.assertTrue(0 < ready["port"] <= 65535)
            url = f"http://127.0.0.1:{ready['port']}/healthz"
            with self.assertRaises(urllib.error.HTTPError) as error:
                urllib.request.urlopen(url, timeout=3)
            self.assertEqual(error.exception.code, 401)
            error.exception.close()
            request = urllib.request.Request(
                url, headers={"Authorization": f"Bearer {TOKEN}"}
            )
            with urllib.request.urlopen(request, timeout=3) as response:
                health = json.load(response)
            self.assertFalse(health["providers"]["jev"]["configured"])
            self.assertTrue(health["operations"]["ask"])
            self.assertTrue(health["index_ready"])
            process.stdin.close()
            self.assertEqual(process.wait(timeout=8), 0)
            self.assertEqual(process.stdout.read(), "")
            self.assertNotIn(TOKEN, process.stderr.read())
            with self.assertRaises(OSError):
                urllib.request.urlopen(url, timeout=1)

    def test_bad_bootstrap_is_generic_and_never_leaks_secret(self):
        with tempfile.TemporaryDirectory() as d:
            process = self.launch(d, {"protocol_version": 2, "token": "fake-secret"})
            self.assertNotEqual(process.wait(timeout=8), 0)
            self.assertEqual(process.stdout.read(), "")
            stderr = process.stderr.read()
            self.assertNotIn("fake-secret", stderr)
            self.assertIn("bootstrap", stderr)

    def test_eof_before_bootstrap_exits_without_ready(self):
        with tempfile.TemporaryDirectory() as d:
            process = self.launch(d, None)
            process.stdin.close()
            self.assertNotEqual(process.wait(timeout=8), 0)
            self.assertEqual(process.stdout.read(), "")

    def test_explicit_missing_dotenv_never_emits_ready_or_private_path(self):
        with tempfile.TemporaryDirectory() as d:
            process = self.launch(
                d,
                {"protocol_version": 1, "token": TOKEN},
                ("--dotenv", str(Path(d) / "private-secret-path")),
            )
            # Before the fix startup remains live. Close its parent pipe so this
            # regression remains bounded instead of leaking a child on RED.
            line = ready_line(process, timeout=8)
            if line:
                process.stdin.close()
            code = process.wait(timeout=8)
            self.assertEqual(line, "")
            self.assertEqual(code, 2)
            stderr = process.stderr.read()
            self.assertNotIn("private-secret-path", stderr)
            self.assertNotIn(TOKEN, stderr)
