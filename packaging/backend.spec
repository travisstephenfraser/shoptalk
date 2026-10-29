# Linux onedir. Keep the executable AND its adjacent _internal directory.
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, copy_metadata
import pywhispercpp

root = Path(SPECPATH).parent
site = Path(pywhispercpp.__file__).parent.parent
native = [
    (str(p), "pywhispercpp.libs") for p in (site / "pywhispercpp.libs").glob("*.so*")
]
datas = [
    (str(root / "corpus"), "corpus"),
    (str(root / "prompts"), "prompts"),
    (str(root / "packaging" / "THIRD_PARTY_NOTICES.md"), "."),
    (str(root / "packaging" / "licenses"), "licenses"),
    (str(root / "LICENSE"), "licenses"),
]
for distribution in [
    "pywhispercpp",
    "numpy",
    "fastapi",
    "starlette",
    "pydantic",
    "pydantic_core",
    "uvicorn",
    "python-multipart",
    "annotated-doc",
    "annotated-types",
    "anyio",
    "certifi",
    "charset-normalizer",
    "click",
    "h11",
    "idna",
    "opentelemetry-api",
    "platformdirs",
    "requests",
    "tqdm",
    "typing-extensions",
    "typing-inspection",
    "urllib3",
]:
    datas += copy_metadata(distribution)
datas += collect_data_files("pywhispercpp")

a = Analysis(
    [str(root / "app" / "__main__.py")],
    pathex=[str(root)],
    binaries=native,
    datas=datas,
    hiddenimports=[
        "pywhispercpp.model",
        "_pywhispercpp",
        "numpy",
        "uvicorn.logging",
        "uvicorn.loops.asyncio",
        "uvicorn.protocols.http.h11_impl",
        "uvicorn.lifespan.on",
    ],
    excludes=["tkinter", "matplotlib", "httpx", "evals", "tests"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="delightfully-backend",
    debug=False,
    strip=False,
    upx=False,
    console=True,
)
coll = COLLECT(
    exe, a.binaries, a.datas, strip=False, upx=False, name="delightfully-backend"
)
