# CLAUDE.md

## What this is

An engineering spike for the CS 160 group project (Team 20/J): a backend that answers a shop worker's spoken question from the shop's own documents. The design and its review record are in `docs/design.md`; read that before changing the pipeline. The team's documents live in the sibling repo `../group`, which stays documents-only.

It is a spike, not input to the team's idea selection. The remote is the private GitHub repo `travisstephenfraser/cs160-delightfully-ai` (branch `main`); the local folder keeps the name `group-backend`. Fetch right before any push, and push only when Travis asks.

## State

Milestone 1 (first signal) ran on 2026-10-08, and Travis chose to continue on 2026-10-09. Milestone 2 (corpus and question sets) has a task breakdown in `docs/superpowers/plans/2026-10-09-milestone-2-corpus-and-question-sets.md`; it waits on his review, and no milestone 2 code or data exists yet. The build order is in `docs/design.md`. That run's rows and printed summary are in `docs/results/`, and `README.md` carries the numbers with their limits; when a number changes, change it in both.

## Commands

```bash
.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -t .   # offline, no keys needed
.venv/bin/python -m evals.first_signal                                         # paid: about 2 cents of Jev and Claude
```

The venv is built from `/opt/homebrew/bin/python3`. Everything so far is stdlib; Flask arrives with the server at milestone 6.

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
