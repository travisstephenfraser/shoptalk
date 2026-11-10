# CLAUDE.md

## What this is

An engineering spike for the CS 160 group project (Team 20/J): a backend that answers a shop worker's spoken question from the shop's own documents. The design and its review record are in `docs/design.md`; read that before changing the pipeline. The team's documents live in the sibling repo `../group`, which stays documents-only.

It is a spike, not input to the team's idea selection. The remote is the private GitHub repo `travisstephenfraser/cs160-delightfully-ai` (branch `main`); the local folder keeps the name `group-backend`. Fetch right before any push, and push only when Travis asks.

## This branch

`web-app` (based on `uv-fastapi`) implements `docs/superpowers/plans/2026-11-09-shoptalk-web-app.md`; the design is `docs/superpowers/specs/2026-11-09-shoptalk-web-app-design.md`. Milestone 2 (corpus and question sets) is merged in. `docs/superpowers/plans/` and the progress ledger under `.superpowers/sdd/` hold the task order and rulings.

## State

Milestone 1 (first signal) ran on 2026-10-08, and Travis chose to continue on 2026-10-09. Milestone 2 (corpus and question sets) is being built on the branch `milestone-2` from the task breakdown in `docs/superpowers/plans/2026-10-09-milestone-2-corpus-and-question-sets.md`. As of 2026-10-11 the corpus (131 passages), the 175-row question pool, the anchor rows and the checks are built and committed. The split is not locked: Task 8 waits on Travis for a word that picks 20 labels to check, then a second word that locks the split. Tasks 9 (his anchor check), 10 (his recordings) and 11 (the write-up) follow. The progress ledger, with every ruling made along the way, is `.superpowers/sdd/2026-10-09-milestone-2-corpus-and-question-sets/progress.md` (ignored by git). `README.md` still describes milestone 2 as planned; Task 11 rewrites it. The build order is in `docs/design.md`. That run's rows and printed summary are in `docs/results/`, and `README.md` carries the numbers with their limits; when a number changes, change it in both.

## Commands

```bash
uv sync --locked --python 3.13 --group test
uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t . -v   # offline, builder-visible suite
# python -m evals.first_signal is PAID; do not run without separate approval.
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
- **Never push** without Travis asking; fetch right before any push.
