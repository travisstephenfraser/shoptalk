# CLAUDE.md

## What this is

An engineering spike for the CS 160 group project (Team 20/J): a backend that answers a shop worker's spoken question from the shop's own documents. The design and its review record are in `docs/design.md`; read that before changing the pipeline. The team's documents live in the sibling repo `../group`, which stays documents-only.

It is a spike, not input to the team's idea selection. The remote is the private GitHub repo `travisstephenfraser/cs160-delightfully-ai` (branch `main`); the local folder keeps the name `group-backend`. Fetch right before any push. Push to `main` only when Travis asks; teammates (and their agents) push their own branches and open a pull request.

## Branches

`main` carries the web app (merged from `web-app` on 2026-11-10), built from `docs/superpowers/plans/2026-11-09-shoptalk-web-app.md` and `docs/superpowers/plans/2026-11-10-needs-gaps.md`; the design is `docs/superpowers/specs/2026-11-09-shoptalk-web-app-design.md`. Start new work on a branch off `main`. `web-app` is kept but tracks `origin/uv-fastapi`, so never bare-push from it. The hosted team demo is described in `docs/web-app.md` (Hosted team demo).

## State

Milestone 1 (first signal) ran on 2026-10-08. Milestone 2 (131-passage corpus, 175-row question pool, anchor rows and checks) is merged; its split is **not locked** (the lock waits on Travis's two words, then his anchor check, recordings and write-up). As of 2026-11-10 the web app is built, reviewed (two Codex code reviews and a plan review, all P0/P1 fixed) and merged into `main`: the backend speaks protocol 2, the ShopTalk front end lives in `web/` (Svelte 5 + Vite), `python -m app.web` serves it in team or session mode, `app/testing_app.py` plus `web/e2e/` give a browser acceptance over fake providers, and the test app is hosted for the team on Vercel. What is still open (Patrick's gate-flip review and protocol decision, custodian tests, the parked gate items, the script's approval, the human probe, the paid smoke and the voice test) is listed in `docs/HANDOFF.md`. `docs/web-app.md` is the web app's guide. Milestone-1 numbers are in `docs/results/` and `docs/historical-readme.md` carries them with their limits; when a number changes, change it in both.

## Commands

```bash
uv sync --locked --python 3.13 --group test
uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t . -v   # offline, builder-visible suite
SHOPTALK_CUSTODIAN=1 uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t . -v   # Travis only (reads the pool)
pnpm --dir web test && pnpm --dir web check                       # front-end unit tests and type check
pnpm --dir web build && pnpm --dir web e2e                        # browser acceptance, installed Chrome, fake providers
# python -m evals.first_signal is PAID (about 2 cents of Jev and Claude); do not run without separate approval.
```

The venv is managed by uv (CPython 3.13). Dependencies are pinned in `uv.lock`; FastAPI and Uvicorn replace the unused Flask placeholder. Models and builds stay outside Git. See `docs/verification.md` for the full packaging commands. The README (`docs/historical-readme.md` for the older one) and `docs/backend-guide.md` hold the technical detail.

## Rules that are easy to break

- **Every value in `corpus/` is invented.** Each file says so at the top. Never present a torque or thickness from it as real.
- **Tests come first**, and the suite must pass with warnings as errors before a paid run.
- **Every Jev reply goes through `jev.validate` before anything reads it.** A reply that fails is an error row, never a miss and never a hit.
- **Jev answers each question against the state alone.** A yes/no question cannot see the text of another question's options, so `answerable` only exists in the `state` shape, where the passages sit in the state.
- **Jev's model is pinned** (`jev-1.13.0`); the validator rejects a reply from any other version.
- **Chunk ids are positional** (`<file stem>#<n>`). Adding or moving a section renumbers the ones after it, and `evals/first_signal.jsonl` names gold chunks by id. `tests/test_db.py` fails if a gold id goes missing.
- **Keys are in `.env`** (mode 0600, ignored by git). Never print it.
- **`docs/HANDOFF.md` is the one handoff, and it is replaced, never appended to.** Whenever the state of the work changes (a task done, a decision made, a branch merged), rewrite the whole file for someone cloning the repo cold, with today's date at the top. Do not add a second handoff file or a dated copy.
- **Eval results carry their limits.** One author wrote the corpus and the questions, so say so wherever a number is quoted.
- **Protect the unlocked split.** Implementers do not open `evals/pool.jsonl`, do not run `evals.m2_check`, and run the builder-visible suite, which skips the pool-reading structure tests in `tests/test_sets.py` (they need `SHOPTALK_CUSTODIAN=1`). Travis runs those as custodian and reports pass/fail only.
- **Never read or print `.env`, credentials, held-out questions or real worker audio.** No paid or vendor calls without separate approval.
- **`app/testing_app.py` is test-only.** Nothing under `app/` imports it and `packaging/backend.spec` excludes it; keep it that way.
- **Board text never reaches Ask or a model payload.** Notes show in Docs only, in their own block.
- **Never push to `main`** without Travis asking; fetch right before any push. Teammates push only their own branches and open a PR.
