"""Build one Linux onedir outside the checkout and hash its complete layout."""

import argparse
import hashlib
import importlib.metadata
import json
import platform
import sqlite3
import ssl
import subprocess
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.is_relative_to(ROOT):
        parser.error("build output must be outside the checkout")
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        parser.error("this packaging proof is Linux x86-64 only")
    output.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--distpath",
            str(output / "dist"),
            "--workpath",
            str(output / "work"),
            str(ROOT / "packaging" / "backend.spec"),
        ],
        cwd=ROOT,
        check=True,
    )
    bundle = output / "dist" / "delightfully-backend"
    files = {}
    for path in sorted(bundle.rglob("*")):
        if path.is_file():
            with path.open("rb") as stream:
                files[str(path.relative_to(bundle))] = hashlib.file_digest(
                    stream, "sha256"
                ).hexdigest()
    manifest = {
        "target": "linux-x86_64",
        "platform": platform.platform(),
        "libc": platform.libc_ver(),
        "python": sys.version,
        "build_interpreter": sys.executable,
        "entrypoint": "delightfully-backend",
        "layout": "PyInstaller onedir; _internal required",
        "resources": ["_internal/corpus", "_internal/prompts"],
        "native_runtime": {
            "openssl": ssl.OPENSSL_VERSION,
            "sqlite": sqlite3.sqlite_version,
            "zlib": zlib.ZLIB_RUNTIME_VERSION,
        },
        "runtime_data": "explicit --data-dir; never inside install resources",
        "models_bundled": False,
        "credentials_bundled": False,
        "dependencies": {
            p: importlib.metadata.version(p)
            for p in (
                "fastapi",
                "starlette",
                "uvicorn",
                "pydantic",
                "python-multipart",
                "pywhispercpp",
                "numpy",
                "pyinstaller",
            )
        },
        "native_libraries": [name for name in files if ".so" in name],
        "sha256": files,
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(
        json.dumps(
            {
                "bundle": str(bundle),
                "manifest": str(output / "manifest.json"),
                "files": len(files),
            }
        )
    )


if __name__ == "__main__":
    main()
