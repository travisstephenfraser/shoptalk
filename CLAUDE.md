# CLAUDE.md

## What this is

An engineering spike for the CS 160 group project (Team 20/J): a backend that answers a shop worker's spoken question from the shop's own documents. The design and its review record are in `docs/design.md`; read that before changing the pipeline. The team's documents live in the sibling repo `../group`, which stays documents-only.

It is a spike, not input to the team's idea selection. The remote is the private GitHub repo `travisstephenfraser/cs160-delightfully-ai` (branch `main`); the local folder keeps the name `group-backend`. Fetch right before any push, and push only when Travis asks.

## Current POC checkout (`uv-fastapi`, resumed 2026-10-28)

Backend Tasks 1–6 and backend packaging now exist under the saved desktop plan.
Read `docs/poc-contract.md` (wire unchanged) and `docs/verification.md` before
integration. Real providers/pipeline/local WAV services are wired; no runtime
fake fallback. Linux packaged/native evidence is synthetic-only, not microphone,
GUI or macOS proof. Direct Jev remains `jev-1.13.0`; OpenRouter Jev has a separately
exact namespaced/dated expectation. Haiku OpenRouter is the explicitly selected
mutable alias `anthropic/claude-haiku-5.5`, **not** the failed dated snapshot profile.
Never normalize returned IDs or silently switch models/providers to pass checks.

The user explicitly requested local commits after supervisor acceptance of bounded
r7 offline/headless integration on 2026-10-28. The local backend POC commit and
sibling desktop `poc` commit preserve the implementation; generated artifacts/models/
credentials remain ignored. Fresh source review's three P1s have regression-first
fixes, a supervisor-rerun 169-test suite and desktop/native/resource verification;
all suites were rerun successfully before committing. This is
not GUI/audio/live-provider/research or release acceptance. No push/deploy/history rewriting/shared
milestone integration. The user authorized USD 1 TOTAL synthetic-only application
smoke spending, backend worker only after offline green; **USD 0.000413734 actual**
spent (six attempts, USD 0.06 conservative reservation). The supervisor-directed
one alias rerun returned FAIL/unconfirmed quote after blocked drafts, not PASS;
no live verifier success. **Stop paid calls now** on that unresolved check/compatibility
gap; no paid research evaluation or other models. Desktop/reviewer may not spend.
Explicit root `.env` is ignored/mode 0600; never print it. Sidecar never searches
cwd for dotenv. Research eval loader now shares explicit settings/profile validation.

The resumed backend fixes a demonstrated OFFLINE native-citation segmentation
bug, not the unknown historical live cause. Complete sentences use their associated
exact spans; only whitespace/terminal punctuation may be uncited, and numeric
support remains isolated to each contributing block. Per-attempt blocker metadata
is codes/counts only, never raw drafts. The authorized three-P1 follow-up adds
positive selected-job binding before whole-document quotation, blocks spelled
teen quantities, and retains UUID cancellation before registration.
Unknown-ID cancellation can now reserve one of 1024 unmatched session-only slots,
without expiry/eviction; full/completed-uncancelled/new-after-shutdown IDs return
false. Read `docs/poc-contract.md` for exact semantics; wire shapes are unchanged.
**169 offline tests pass**; final immutable application **r7** manifest/build/
read-only smokes are in `docs/verification.md`. R5/r6 and earlier artifacts remain
untouched. No additional paid calls were made.

Current verifier/parser limits, supervisor verification and native evidence are in
`docs/verification.md`; the single `docs/HANDOFF.md` is current with r7 and the
consolidated human gates. The stopped old workflow must not be resumed. All resume
workers have returned; no worker owns either repository now. Preserve both local
POC commits and any later user edits. Do not fabricate research closure or switch
to the historical milestone-2 branch.

## Historical research state

Milestone 1 (first signal) ran on 2026-10-08, and Travis chose to continue on 2026-10-09. Milestone 2 (corpus and question sets) is being built on the branch `milestone-2` from the task breakdown in `docs/superpowers/plans/2026-10-09-milestone-2-corpus-and-question-sets.md`. As of 2026-10-11 the corpus (131 passages), the 175-row question pool, the anchor rows and the checks are built and committed. The split is not locked: Task 8 waits on Travis for a word that picks 20 labels to check, then a second word that locks the split. Tasks 9 (his anchor check), 10 (his recordings) and 11 (the write-up) follow. The progress ledger, with every ruling made along the way, is `.superpowers/sdd/2026-10-09-milestone-2-corpus-and-question-sets/progress.md` (ignored by git). `README.md` still describes milestone 2 as planned; Task 11 rewrites it. The build order is in `docs/design.md`. That run's rows and printed summary are in `docs/results/`, and `README.md` carries the numbers with their limits; when a number changes, change it in both.

## Commands

```bash
uv sync --locked --python /home/ktsg/.local/share/uv/python/cpython-3.13-linux-x86_64-gnu/bin/python3.13 --group build
uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t . # offline
# python -m evals.first_signal is PAID; do not run without separate approval.
```

The local venv uses uv-managed CPython 3.13.15. Dependencies are pinned in uv.lock;
FastAPI/Uvicorn replace the unused Flask placeholder. Models/builds stay outside Git.
See docs/verification.md for complete Linux build and outside-checkout smoke commands.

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
