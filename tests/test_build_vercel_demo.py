"""The Vercel demo bundle holds what the demo needs and nothing it must not publish."""

import json
import tempfile
import unittest
from pathlib import Path

from deploy import build_vercel_demo

ROOT = Path(__file__).resolve().parent.parent


class BuildVercelDemoTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        tmp = Path(self.temp.name)
        self.mockups = tmp / "mockups"
        self.mockups.mkdir()
        (self.mockups / "index.html").write_text("<p>mockups</p>")
        (self.mockups / "board.html").write_text("<p>board</p>")
        self.static = tmp / "dist"
        (self.static / "assets").mkdir(parents=True)
        (self.static / "index.html").write_text(
            "<html><head></head><body></body></html>"
        )
        (self.static / "assets" / "app.js").write_text("1")
        self.out = tmp / "out"
        build_vercel_demo.build(self.out, mockups=self.mockups, static=self.static)

    def test_only_mockups_sit_outside_api(self):
        public = sorted(
            str(p.relative_to(self.out))
            for p in self.out.rglob("*")
            if p.is_file()
            and p.relative_to(self.out).parts[0] not in ("api", ".vercel")
        )
        self.assertEqual(
            public,
            [
                ".python-version",
                "board.html",
                "index.html",
                "requirements.txt",
                "vercel.json",
            ],
        )

    def test_bundle_has_the_demo_and_nothing_secret(self):
        lib = self.out / "api" / "_demo"
        for needed in (
            "app/web.py",
            "app/testing_app.py",
            "deploy/vercel_demo.py",
            "tests/test_pipeline.py",
            "tests/__init__.py",
            "corpus/front-brake-pads.md",
            "corpus/contacts.json",
            "prompts/session-catalog-v1.json",
            "roster.example.json",
            "web/dist/index.html",
            "web/dist/assets/app.js",
        ):
            with self.subTest(needed=needed):
                self.assertTrue((lib / needed).is_file())
        self.assertTrue((self.out / "api" / "index.py").is_file())
        names = {p.name for p in self.out.rglob("*")}
        for banned in (
            ".env",
            "pool.jsonl",
            "__pycache__",
            "board.sqlite3",
            "requests.sqlite3",
        ):
            with self.subTest(banned=banned):
                self.assertNotIn(banned, names)
        self.assertFalse((lib / "evals").exists())
        self.assertFalse((lib / "data").exists())
        # Only the test modules the demo imports.
        self.assertEqual(
            sorted(p.name for p in (lib / "tests").iterdir()),
            ["__init__.py", "test_pipeline.py"],
        )

    def test_requirements_drop_the_native_whisper_binding(self):
        reqs = (self.out / "requirements.txt").read_text()
        self.assertIn("fastapi==", reqs)
        self.assertIn("numpy==", reqs)
        self.assertNotIn("pywhispercpp", reqs)
        self.assertEqual((self.out / ".python-version").read_text().strip(), "3.13")

    def test_every_demo_path_goes_to_the_function(self):
        config = json.loads((self.out / "vercel.json").read_text())
        self.assertIsNone(config["framework"])
        sources = {r["source"]: r["destination"] for r in config["rewrites"]}
        for source in ("/app", "/app/unlock", "/api/:path*", "/assets/:path*"):
            with self.subTest(source=source):
                self.assertEqual(sources[source], "/api/index")
        self.assertEqual(
            config["functions"]["api/index.py"]["includeFiles"], "api/_demo/**"
        )
