"""Assemble the Vercel bundle for the hosted team demo.

    uv run --locked python -m deploy.build_vercel_demo --mockups ABS [--out build/vercel-demo]

The bundle replaces the `shoptalk-mockups` project's content, so it carries the mockup pages (the
same files as before) in `public/`, which is then the project's only static output, and the demo
under `/app`. Everything else lives in `api/_demo/`; `api/index.py` is the one function. The bundle holds no
`.env`, no `evals/`, no `data/` and only the test module the demo imports.
"""

import argparse
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEST_MODULES = ("__init__.py", "test_pipeline.py")
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store", ".env*")

INDEX = '''"""Vercel entry: the hosted team demo (deploy/vercel_demo.py)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_demo"))

from deploy.vercel_demo import create  # noqa: E402

app = create()
'''

CONFIG = {
    "framework": None,
    "functions": {"api/index.py": {"includeFiles": "api/_demo/**", "maxDuration": 30}},
    "rewrites": [
        {"source": "/app", "destination": "/api/index"},
        {"source": "/app/unlock", "destination": "/api/index"},
        {"source": "/api/:path*", "destination": "/api/index"},
        {"source": "/assets/:path*", "destination": "/api/index"},
    ],
}


def requirements() -> str:
    """Runtime pins from uv.lock, without the native Whisper binding (the demo's voice is fake)."""
    exported = subprocess.run(
        ["uv", "export", "--locked", "--no-dev", "--no-hashes", "--no-emit-project"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    lines = [
        line
        for line in exported.splitlines()
        if line.strip()
        and not line.lstrip().startswith("#")
        and not line.startswith("pywhispercpp")
    ]
    return "\n".join(lines) + "\n"


def build(out: Path, *, mockups: Path, static: Path = ROOT / "web" / "dist") -> Path:
    if not (static / "index.html").is_file():
        raise SystemExit("Build the front end first: pnpm --dir web build")
    if out.exists():
        shutil.rmtree(out)
    lib = out / "api" / "_demo"
    lib.mkdir(parents=True)
    (out / "public").mkdir()
    for page in sorted(Path(mockups).glob("*.html")):
        shutil.copy2(page, out / "public" / page.name)
    for folder in ("app", "corpus", "prompts"):
        shutil.copytree(ROOT / folder, lib / folder, ignore=IGNORE)
    (lib / "deploy").mkdir()
    for name in ("__init__.py", "vercel_demo.py"):
        shutil.copy2(ROOT / "deploy" / name, lib / "deploy" / name)
    (lib / "tests").mkdir()
    for name in TEST_MODULES:
        shutil.copy2(ROOT / "tests" / name, lib / "tests" / name)
    shutil.copy2(ROOT / "roster.example.json", lib / "roster.example.json")
    shutil.copytree(static, lib / "web" / "dist", ignore=IGNORE)
    (out / "api" / "index.py").write_text(INDEX)
    (out / "requirements.txt").write_text(requirements())
    (out / ".python-version").write_text("3.13\n")
    (out / "vercel.json").write_text(json.dumps(CONFIG, indent=2) + "\n")
    return out


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(prog="python -m deploy.build_vercel_demo")
    parser.add_argument("--mockups", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=ROOT / "build" / "vercel-demo")
    args = parser.parse_args(argv)
    print(build(args.out, mockups=args.mockups))


if __name__ == "__main__":
    main()
