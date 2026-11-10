"""Build a native Linux x86-64 or macOS arm64 onedir outside the checkout."""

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


def build_target(system: str, machine: str) -> str:
    targets = {("Linux", "x86_64"): "linux-x86_64", ("Darwin", "arm64"): "macos-arm64"}
    try:
        return targets[system, machine]
    except KeyError:
        raise ValueError("native Linux x86-64 or macOS arm64 host required") from None


def bundle_inventory(
    bundle: Path, *, preserve_links: bool = True
) -> tuple[dict[str, str], dict[str, str]]:
    bundle = bundle.resolve(strict=True)
    for name in (
        "delightfully-backend",
        "_internal/prompts/config-v2.json",
        "_internal/prompts/ask-v2.json",
    ):
        if not (bundle / name).is_file():
            raise ValueError("complete executable and prompt resources required")
    if not (bundle / "_internal/corpus").is_dir():
        raise ValueError("corpus resources required")
    files, links = {}, {}
    for path in sorted(bundle.rglob("*")):
        name = path.relative_to(bundle).as_posix()
        if path.is_symlink():
            target = path.readlink()
            try:
                resolved = path.resolve(strict=True)
            except (OSError, RuntimeError):
                raise ValueError("dangling or cyclic bundle link") from None
            if target.is_absolute() or not resolved.is_relative_to(bundle):
                raise ValueError("bundle link escapes onedir")
            if resolved.is_dir() and path.parent.is_relative_to(resolved):
                raise ValueError("directory link creates an ancestor traversal cycle")
            if preserve_links:
                links[name] = target.as_posix()
                continue
        if path.is_file():
            with path.open("rb") as stream:
                files[name] = hashlib.file_digest(stream, "sha256").hexdigest()
        elif not path.is_dir():
            raise ValueError("unsupported bundle file type")
    return files, links


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.is_relative_to(ROOT):
        parser.error("build output must be outside the checkout")
    try:
        target = build_target(platform.system(), platform.machine())
    except ValueError as error:
        parser.error(str(error))
    if output.exists():
        parser.error("output already exists; choose a new build directory")
    output.mkdir(parents=True, exist_ok=False)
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
    files, links = bundle_inventory(bundle, preserve_links=target == "macos-arm64")
    manifest = {
        "target": target,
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
        "native_libraries": [
            name for name in files if ".so" in name or name.endswith(".dylib")
        ],
        "sha256": files,
    }
    if target == "macos-arm64":
        manifest["symlinks"] = links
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
