# Delightfully.ai

A local question-answering experiment for **CS 160 Team 20**. We’re exploring whether
someone doing maintenance work could type or speak a question and get a short answer
linked to the shop’s own documents. This is a prototype, not a finished product or a
decision about the team’s final users or design.

## This branch: ShopTalk web app

The `web-app` branch builds a browser-based ShopTalk app on top of this backend and the
milestone-2 corpus and question sets. The plan is
[`docs/superpowers/plans/2026-11-09-shoptalk-web-app.md`](docs/superpowers/plans/2026-11-09-shoptalk-web-app.md)
and the design is in
[`docs/superpowers/specs/2026-11-09-shoptalk-web-app-design.md`](docs/superpowers/specs/2026-11-09-shoptalk-web-app-design.md).
It is work in progress; the sections below describe the `uv-fastapi` backend it starts from.

## What’s different from `main`?

Compared with the local `main` branch as of 2026-10-29:

| | `main` | This branch: `uv-fastapi` |
| --- | --- | --- |
| Purpose | Early experiment measuring document search and AI passage selection. | Backend for a local desktop prototype; the desktop interface lives in the separate `delightfully-desktop` repository. |
| Answers | Tests passage selection and a simpler AI-answering approach. | Adds source-linked answers and checks; can quote safety text, return no answer, or report a failure. |
| Voice | Not implemented. | Adds on-device transcription, with transcript review before a separate Ask action. Typed questions remain available. |
| App connection | No running app service. | Adds a private connection between the desktop interface and this backend, cancellation, and usage/cost reporting. |

## Quick start (backend checks)

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then open a
terminal in this repository’s folder with **`uv-fastapi` already checked out**:

```bash
uv sync --locked --python 3.13
uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t .
```

The first command installs the pinned dependencies and may download Python 3.13.
The tests run offline with fake AI responses: **no API keys, speech model or paid
calls needed**. A successful run ends with `OK`.

**Want the screens?** Use the separate `delightfully-desktop` repository’s setup
instructions. It launches this backend; this repository alone has no browser UI.

## Tech stack and new dependencies

The existing **Python + SQLite** document search and **Jev + Claude** AI clients
remain. This branch replaces `main`’s unused Flask placeholder with tools for a
local app backend:

| Tool | What it adds |
| --- | --- |
| **uv + `uv.lock`** | Manages the Python environment and locks dependency versions so developers use the same setup. |
| **FastAPI + Uvicorn** | Defines and runs the private, same-computer service the desktop app talks to—not a deployed website. |
| **Starlette + python-multipart** | Handles requests and incoming WAV audio uploads. Starlette underpins FastAPI. |
| **pywhispercpp** | Runs Whisper speech-to-text locally on the CPU. Its speech model is a separate file, not bundled or automatically downloaded. |
| **Pydantic + NumPy** (indirect dependencies) | Check request/response formats and prepare audio samples, respectively. Installed through the packages above. |
| **HTTPX** (tests only) | Exercises the local API in offline tests. |
| **PyInstaller + Hatchling** (build tools) | Build the standalone backend bundle and Python package, respectively. Linux packaging is verified; macOS arm64 workflow preparation is not native verification. |

Exact versions and dependency groups live in [`pyproject.toml`](pyproject.toml)
and [`uv.lock`](uv.lock); full configuration and packaging instructions stay in the
[technical guide](docs/backend-guide.md). For an Apple Silicon desktop `.app`/DMG,
the sibling desktop repository has `docs/macos-build.md` and a manual GitHub Actions
workflow; no macOS artifact has been built or verified yet.

## What to keep in mind

- **Nothing is deployed.** Desktop controls and real speech remain unverified.
  A fully checked AI-written answer has not yet been demonstrated with live services.
- **The test documents and their values are invented.** Never use them for real
  maintenance. Sources and automated checks do not guarantee correctness or safety.
- **The packaged prototype lacks the latest citation-checking fix** in this branch.
- Voice transcription stays on the computer, but answering sends question text and
  relevant document passages to external AI services. Real workplace material needs
  explicit permission and an agreed data-handling approach.

## More detail

- [Technical guide](docs/backend-guide.md) — setup, configuration and implementation details.
- [Historical research record](docs/historical-readme.md) — earlier experiments, results and plans.
- [Handoff](docs/HANDOFF.md) · [Verification record](docs/verification.md) · [Desktop/backend contract](docs/poc-contract.md).
