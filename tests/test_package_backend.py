"""Packaging boundaries use synthetic filesystem fixtures, never a real build."""

import hashlib
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

from scripts import package_backend


class PackageBackendTests(unittest.TestCase):
    def target(self, system, machine):
        function = getattr(package_backend, "build_target", None)
        assert callable(function), "native target validation is missing"
        return function(system, machine)

    def inventory(self, root, **kwargs):
        function = getattr(package_backend, "bundle_inventory", None)
        assert callable(function), "complete onedir inventory is missing"
        return function(root, **kwargs)

    def fixture(self, root):
        (root / "_internal/corpus").mkdir(parents=True)
        (root / "_internal/prompts").mkdir()
        (root / "delightfully-backend").write_bytes(b"synthetic executable")
        (root / "delightfully-backend").chmod(0o755)
        (root / "_internal/corpus/example.md").write_bytes(b"fictional corpus")
        (root / "_internal/prompts/config-v2.json").write_text("{}")
        (root / "_internal/prompts/ask-v2.json").write_text("{}")

    def test_native_target_matrix_rejects_cross_builds(self):
        self.assertEqual(self.target("Linux", "x86_64"), "linux-x86_64")
        self.assertEqual(self.target("Darwin", "arm64"), "macos-arm64")
        for system, machine in [
            ("Linux", "aarch64"),
            ("Darwin", "x86_64"),
            ("Windows", "AMD64"),
        ]:
            with (
                self.subTest(system=system, machine=machine),
                self.assertRaises(ValueError),
            ):
                self.target(system, machine)

    def test_inventory_hashes_payload_and_preserves_framework_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture(root)
            framework = root / "_internal/Python.framework"
            (framework / "Versions/3.13").mkdir(parents=True)
            (framework / "Versions/3.13/Python").write_bytes(b"native library")
            (framework / "Versions/Current").symlink_to(
                "3.13", target_is_directory=True
            )
            (framework / "Python").symlink_to("Versions/Current/Python")
            files, links = self.inventory(root)
            self.assertEqual(
                files["_internal/Python.framework/Versions/3.13/Python"],
                hashlib.sha256(b"native library").hexdigest(),
            )
            self.assertNotIn("_internal/Python.framework/Python", files)
            self.assertEqual(
                links,
                {
                    "_internal/Python.framework/Python": "Versions/Current/Python",
                    "_internal/Python.framework/Versions/Current": "3.13",
                },
            )

    def test_linux_file_link_inventory_retains_legacy_hash_shape(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture(root)
            (root / "_internal/alias").symlink_to("corpus/example.md")
            files, links = self.inventory(root, preserve_links=False)
            self.assertEqual(links, {})
            self.assertEqual(
                files["_internal/alias"], files["_internal/corpus/example.md"]
            )

    def test_inventory_rejects_unsafe_links(self):
        for target in ("../../outside", "/etc/hosts", "missing", "loop", "."):
            with self.subTest(target=target), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp) / "bundle"
                self.fixture(root)
                (Path(tmp) / "outside").write_bytes(b"outside")
                (root / "_internal/loop").symlink_to(target)
                with self.assertRaises(ValueError):
                    self.inventory(root)

    def test_inventory_requires_executable_and_real_corpus_prompts(self):
        for missing in (
            "delightfully-backend",
            "_internal/prompts/config-v2.json",
            "_internal/prompts/ask-v2.json",
        ):
            with self.subTest(missing=missing), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                self.fixture(root)
                (root / missing).unlink()
                with self.assertRaises(ValueError):
                    self.inventory(root)

    def test_existing_output_is_never_reused(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            marker = output / "manifest.json"
            marker.write_text('{"preserve":true}')
            with (
                patch.object(sys, "argv", ["package_backend", "--output", tmp]),
                patch.object(package_backend.platform, "system", return_value="Linux"),
                patch.object(
                    package_backend.platform, "machine", return_value="x86_64"
                ),
                patch.object(package_backend.subprocess, "run") as run,
                redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit),
            ):
                package_backend.main()
            self.assertEqual(json.loads(marker.read_text()), {"preserve": True})
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
