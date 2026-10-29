# Local POC native redistribution notices

The onedir bundles CPython and third-party libraries; it is not a statically
linked or system-independent executable. No model or credentials are bundled.

- pywhispercpp 1.5.1: MIT, https://github.com/absadiki/pywhispercpp
- whisper.cpp 1.8.5 / ggml 0.13.1 native libraries in that wheel: MIT,
  https://github.com/ggml-org/whisper.cpp and https://github.com/ggml-org/ggml
- NumPy 2.5.4: BSD-3-Clause. Its bundled OpenBLAS uses BSD-3-Clause;
  libgfortran uses GPL with the GCC Runtime Library Exception; libquadmath uses
  LGPL-2.1-or-later. Full texts and notices are preserved in the NumPy wheel's
  `numpy-2.5.4.dist-info/licenses/LICENSE.txt` inside the onedir.
- CPython 3.13.15: Python Software Foundation license. This standalone build reports
  OpenSSL 3.5.7 (Apache-2.0), SQLite 3.53.1 (public domain,
  https://sqlite.org/copyright.html), and zlib 1.3.2 (Zlib license). OpenSSL/zlib
  texts are included. The copied host libz is zlib-ng-compat 2.3.3 (Zlib license),
  with its text included separately.
- FastAPI / Starlette / Pydantic: MIT; Uvicorn: BSD-3-Clause;
  python-multipart: Apache-2.0.
- libgomp included by the upstream wheel and copied libgcc/libstdc++ runtimes:
  GNU GPL with GCC Runtime Library Exception,
  https://www.gnu.org/licenses/gcc-exception-3.1.html.
- PyInstaller bootloader: GPL-2.0-or-later with the PyInstaller exception,
  https://pyinstaller.org/en/stable/license.html.

Distribution metadata including license files is included where supplied by the
runtime distributions, including transitive dependency metadata. FastAPI native
telemetry and automatic exporters are explicitly disabled. Principal upstream
native license texts are in
`packaging/licenses/` and copied into the onedir. This is an unsigned local proof,
not a release/legal clearance or an exhaustive standalone-CPython legal audit.
System glibc, libm, libpthread, librt/libutil/libdl and the ELF loader remain host
dependencies; some compiler runtimes are copied into `_internal/` as recorded by
the manifest. macOS/Metal is not verified.

The separately provisioned base.en is an OpenAI Whisper-derived ggml model,
MIT licensed, from https://huggingface.co/ggerganov/whisper.cpp at pinned revision
5359861c739e955e79d9a303bcbc70fb988958b1. It remains outside Git and the bundle.
