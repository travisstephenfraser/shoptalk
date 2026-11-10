# Delightfully.ai

A local question-answering experiment for **CS 160 Team 20**. We’re exploring whether
someone doing maintenance work could type or speak a question and get a short answer
linked to the shop’s own documents. This is a prototype, not a finished product or a
decision about the team’s final users or design.

## This branch: ShopTalk web app

The `web-app` branch adds **ShopTalk**, a browser front end served by this backend on
`127.0.0.1`: Ask (voice or typed) answers from the shop's documents, a role-play board where
coworkers answer the questions Ask can't, and a Docs library. It is built and tested offline; it has
not been run with paid providers, real speech or outside participants yet.

```bash
pnpm --dir web install --frozen-lockfile && pnpm --dir web build
install -m 600 /dev/null "$HOME/.shoptalk-settings.env"     # blank keys: reads and misses work
uv run --locked python -m app.web --mode team --data-dir "$PWD/data/web" \
  --settings "$HOME/.shoptalk-settings.env" --roster "$PWD/roster.example.json" --static "$PWD/web/dist"
# open http://127.0.0.1:5057/
```

`--mode session` runs the scripted pilot for outside participants (only lines from
`prompts/session-catalog-v1.json`, which is still pending Travis's approval). Routes, the
test-only app, the browser acceptance, the prepared human steps and the notes for milestones 3 to 5
are in [`docs/web-app.md`](docs/web-app.md). The plan is
[`docs/superpowers/plans/2026-11-09-shoptalk-web-app.md`](docs/superpowers/plans/2026-11-09-shoptalk-web-app.md)
and the design is
[`docs/superpowers/specs/2026-11-09-shoptalk-web-app-design.md`](docs/superpowers/specs/2026-11-09-shoptalk-web-app-design.md).

**Protocol 2 breaks the desktop host.** The backend's wire protocol is now 2 (context in, context
and provenance out); the `delightfully-desktop` host still sends 1 and cannot launch this backend
until it updates. See [`docs/poc-contract.md`](docs/poc-contract.md).

The sections below describe the `uv-fastapi` backend this branch starts from.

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

**Want the screens?** On this branch, build and run ShopTalk as above. The separate
`delightfully-desktop` repository's interface needs its protocol 2 update first.

Front-end checks: `pnpm --dir web test`, `pnpm --dir web check`, and
`pnpm --dir web build && pnpm --dir web e2e` (browser acceptance in the installed Google Chrome).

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
- [ShopTalk web app](docs/web-app.md) · [Handoff](docs/HANDOFF.md) · [Verification record](docs/verification.md) · [Desktop/backend contract](docs/poc-contract.md).
