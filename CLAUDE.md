# CLAUDE.md

## What this is

An engineering spike for the CS 160 group project (Team 20/J): a backend that answers a shop worker's spoken question from the shop's own documents. The design and its review record are in `docs/design.md`; read that before changing the pipeline. The team's documents live in the sibling repo `../group`, which stays documents-only.

It is a spike, not input to the team's idea selection. The remote is the private GitHub repo `travisstephenfraser/cs160-delightfully-ai` (branch `main`); the local folder keeps the name `group-backend`. Fetch right before any push, and push only when Travis asks.

## Current POC checkout (`uv-fastapi`, Opus fixes verified 2026-10-29)

The original “fix all findings” work and local fix commits are preserved. Native
GPT-6.1-sol independent source review subsequently ran against backend **`1267f61`**
and desktop **`f7aa167`**, with **BLOCK**: valid mid-token citation slices still
bypassed numeric checking (B-P1-1/B-P2-4); desktop README named superseded final
hashes/count (P2). The final follow-up exit correction was supported at source level.
No reviewer execution/GUI acceptance was fabricated; Git diffs/status evidence was
supervisor supplied to the read-only reviewer. The user then requested “apply fixes”.
A bounded source/documentation follow-up now corrects those issues. After reviewing
the drafted messages, the user requested local commits: this backend follow-up has
parent `1267f61`; desktop documentation is `deab74f` (parent `f7aa167`). No new
independent acceptance. Do not restart the old workflow/foundation, spawn workers,
make further commits, rebuild/stage artifacts, push or deploy without authorization.
Read `docs/poc-contract.md`, `docs/backend-guide.md`, `docs/verification.md`, single
HANDOFF and the follow-up section in the saved Opus fix plan. `README.md` is the
non-technical branch introduction; the earlier README is in
`docs/historical-readme.md`. No other workers own either
tree. Preserve backend `1267f61`, desktop `f7aa167`, both original parents and all
user work; no branch/history/reset/clean/stash/amend.

**198 offline source tests pass**, no skips. Full-source token matching now requires
a supporting citation to cover the complete atom and any answer-supplied unit;
valid mid-token decimal/code/sign/unit slices cannot manufacture matching values.
Configured Ruff/Ty LSP has no errors/warnings (six test-fixture hints).
Immutable backend application **r9 and the desktop package do not contain this
follow-up**; their earlier all-path/source-bytecode/read-only/empty-key/synthetic
PCM smoke evidence is historical, not proof of current source packaging. Neither
artifact was rebuilt or mutated. No new GUI/audio/live/model calls or downloads.
Full commands/hashes/findings mapping are in verification.md.

Corrections retain exact Jev/model/probability/source/privacy/quantity/deadline
guarantees, no runtime fake fallback: complete numeric/code tokens, unsupported
Unicode/fraction/spelled forms, newline/list/semicolon claims, citation allowlist,
one temporary retry within total budget and all-attempt usage, ambiguity before
procedural hazard quotation, generic vehicle context and valid generated NONE.
Shared result/log/cancel finalization prevents accepted cancellation delivering
PASS; post-final new cancels return false. Unknown-ID reservations remain 1024
unmatched/session-only/no expiry/eviction. Empty HTTP-200 usage means zero vendor
attempts. Authenticated 404/405 use the existing invalid_input envelope; an explicit
unreadable/missing dotenv now errors safely (None remains optional/no cwd search).
Owned-index identity adds parser/schema version; bump `app.db.INDEX_VERSION` when
parser/schema/tokenizer semantics change, preserving logs/unrelated DBs/chunk IDs.
Protocol-v1 fields, corpus/prompts/profiles/research artifacts remain unchanged.

**ZERO new vendor/application/eval calls**. Historical application spend stays
USD **0.000413734 actual / six attempts / USD 0.06 reservation**. Paid calls remain
stopped; unused historical budget is not renewed permission. Historical normal
live FAIL/verifier gap is unresolved, not explained by offline fixes. Direct Jev
remains `jev-1.13.0`; OpenRouter expectations remain exact namespaced/dated IDs;
Haiku OR is the separately approved mutable `anthropic/claude-haiku-5.5` alias,
not the rejected snapshot. Never normalize returned IDs or switch providers/models.

Never read/print `.env`, credentials, held-out questions or real worker audio.
Actual-host tests use empty keys, not vendor asks with dummy keys. No new models,
browser downloads, global installs, paid research, shared milestone integration or
fabricated human/release acceptance. The existing approved model may be used only
for local synthetic tests. Supervisor owns final cross-repository acceptance.

## Historical research state

Milestone 1 (first signal) ran on 2026-10-08, and Travis chose to continue on 2026-10-09. Milestone 2 (corpus and question sets) is being built on the branch `milestone-2` from the task breakdown in `docs/superpowers/plans/2026-10-09-milestone-2-corpus-and-question-sets.md`. As of 2026-10-11 the corpus (131 passages), the 175-row question pool, the anchor rows and the checks are built and committed. The split is not locked: Task 8 waits on Travis for a word that picks 20 labels to check, then a second word that locks the split. Tasks 9 (his anchor check), 10 (his recordings) and 11 (the write-up) follow. The progress ledger, with every ruling made along the way, is `.superpowers/sdd/2026-10-09-milestone-2-corpus-and-question-sets/progress.md` (ignored by git). The earlier README's milestone-2 description and milestone-1 results are preserved in `docs/historical-readme.md`; the root README is now a non-technical branch introduction. Task 11's research write-up remains separate from that documentation move. The build order is in `docs/design.md`. That run's rows and printed summary are in `docs/results/`, and `docs/historical-readme.md` carries the historical numbers with their limits; when a number changes, keep its report and results consistent without relabelling historical evidence as current.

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
