# Delightfully.ai — macOS Actions preparation; Linux r10 delivery still paused

_Last updated: 2026-11-04, user-approved inline macOS packaging/CI preparation._

## Current state — start here

The user requested a **full Apple Silicon macOS app/DMG via GitHub Actions** and
approved implementation in both existing checkouts, preserving local work and
initially leaving changes uncommitted. The user subsequently requested drafted
messages and local commits for the macOS work only; earlier citation runtime/test
edits and detailed local investigation/pause notes remain unstaged. This is a
separate bounded task, **not a restart of the paused Linux r10 desktop build**.
No Mac build or workflow dispatch has run;
no Mac artifact/GUI/audio/live-provider acceptance is established.

- The backend macOS commit has parent
  `3f7ee41133906f2d08b2b119f457e57a2d33546b`, on `uv-fastapi`.
  Existing citation diagnostic edits are preserved, unstaged. Backend commit changes are
  `scripts/package_backend.py`, `packaging/backend.spec`,
  `tests/test_package_backend.py` and current documentation only. Pipeline,
  provider/model/prompt/corpus/protocol behavior is unchanged by this task.
- The desktop macOS commit has parent
  `2791ffc249f3370ba070090ad7e71f72c38d6060`, on `poc` (newer than
  the paused handoff's `7e15253`; no branch was switched). New manual
  workflow `.github/workflows/build-macos.yml` builds a native arm64 backend and
  ad-hoc-signed desktop `.app`/DMG; no Developer-ID signing/notarization. Targeted
  staging, manifest, macOS configuration and native-test portability changes are
  included in the user-requested local commit. Existing untracked resume
  documents/paused plan are preserved.
- Backend packaging now accepts only Linux/x86_64 and Darwin/arm64, refuses
  existing output directories and inventories Mac framework symlinks separately
  with escape/dangling/cycle guards. Linux manifests stay compatible. The Mac
  desktop override copies whole backend/notices directories, preserving links;
  actual DMG verification rejects changed resources, target/architecture mismatch
  or absent microphone purpose text. No integrity/signing exception is waived.
- Fresh commit preflight: the exact staged macOS-only backend snapshot passes
  **204 tests / 21.833 s / OK**; the working tree with preserved earlier citation
  diagnostics passes **205 / 22.405 s / OK**, no skips. The earlier preparation's
  205 / 22.765 s is working-tree evidence, not the committed snapshot's count.
  **73 Vitest + 12 Node script groups** pass (one Node group runs **6 Python
  package fixtures**); Svelte check zero errors/warnings; **31 default Rust +
  5 desktop-feature lib tests, one shared = 35 unique**, Clippy/fmt pass. Python
  Ruff/Ty LSP has no errors/warnings (two cleanup-flow hints); Rust LSP zero
  diagnostics on the changed tests. All commands run on Linux with existing tools.
- Existing staged Linux r10 manifest SHA256 remains
  `446cb92191a2f3a72d817e762a02730b08b66016283393c46f3ac0abc2b80629`;
  all **240 file hashes** rechecked unchanged. No backend/package rebuild,
  restaging, installation, app restart, model inference/download, global install,
  paid/model/vendor/evaluation call or CI dispatch. The subsequent local staging/
  commits are user-requested; no push is authorized or performed.
- Native Mac verification is still open. Workflow YAML/basic structure/action
  pins and Bash syntax were checked; actionlint/full JSON Schema validation were
  unavailable, not silently treated as passing. Framework/signature/DMG behavior,
  macOS 14 compatibility (runner uses 15), physical GUI/microphone, live generated
  PASS, independent review and legal/research gates remain unverified.

### Next step for macOS — requires authorized publication and a manual run

Read desktop `docs/macos-build.md` and the plan
`docs/superpowers/plans/2026-11-04-macos-arm64-actions-build.md`. Coordinate
publication of both source revisions; backend pushes still need Travis's explicit
request. Desktop Actions needs **`BACKEND_REPO_TOKEN`**, read-only Contents access
to the private backend repository. A full backend commit SHA is required at manual
workflow dispatch. No model or Apple secrets are needed. Private macOS Actions can
consume billed minutes. Source edits here are not automatically available to CI.
Do not dispatch/push merely because this handoff names the steps.

The old Linux delivery pause and all consumed live-call permissions remain in
force. Paid credit/citation failures are unresolved; their newer detailed local
notes remain unstaged and are not part of this macOS-only commit. A Mac build
does not fix them or renew any old allowance. Local details/rulings are in the desktop's
ignored `.superpowers/sdd/2026-11-04-macos-arm64-actions-build/progress.md`.

---

## Historical committed handoff — 2026-10-29

# Delightfully.ai — teammate README reorganized; source/packages unchanged

_Last updated: 2026-10-29 PDT, for the documentation-only README reorganization, stack explanation and quick start._

## Current state — start here

The user requested a concise, non-technical introduction comparing this branch
with `main`, with the remaining README content moved elsewhere. Follow-up requests
add a plain-language stack/dependency explanation and a quick start:

- Root [`README.md`](../README.md): teammate introduction, local-main comparison,
  stack overview distinguishing runtime, test/build and indirect dependencies, and
  uv setup/offline-test commands. The quick start assumes this branch is already
  checked out and points to the separate desktop project for the interface.
  No dependencies were added or changed by these documentation edits.
- [`backend-guide.md`](backend-guide.md): the former current technical section,
  including setup/build commands, provider configuration and limitations.
- [`historical-readme.md`](historical-readme.md): the earlier milestone-1/2 README,
  with results, limitations, plans and historical commands preserved.
- Relative links were rebased for the moved documents; `CLAUDE.md` points to their
  new locations. Commands in the guides still assume the repository root.

This is documentation only, not a new implementation, test run, review, build or
research result. The pre-existing local `pyproject.toml` change is not part of this
work and is preserved. No commit, push, deployment, paid call or download is
included. The implementation/review/package checkpoint below is unchanged; its
recorded test results are not newly rerun evidence for this documentation change.
Local Python documentation checks confirmed full moved-content retention, the
verbatim historical handoff block, 52 resolving relative links/anchors, unchanged
branch/HEAD/index and the preserved `pyproject.toml` edit. The stack follow-up was
checked against `pyproject.toml`, `uv.lock`, source imports and main's Flask
placeholder; file hashes confirmed dependency files and moved guides unchanged.
Quick-start flags were checked with `uv sync --help` / `uv run --help`; Python
requirements, default test dependencies and desktop-owned startup were checked
against project configuration and source. `git diff --check` passed. No dependency
sync, app launch, model download or backend test run was performed for these
documentation-only changes.

The remaining independent review **ran** against the requested committed code and
returned **BLOCK**, not acceptance. It found a surviving numeric/citation-boundary
P1 and stale desktop README artifact identities/count (P2). The user then requested
“apply fixes”, then **“make commits”** after reviewing the two drafted messages.
The bounded inline source/documentation follow-up is recorded in those local
commits, with regression-first evidence. Its pre-commit verification passed
**198 offline backend tests**, no skips. No new independent acceptance or packaged
verification is claimed; a local commit does not overturn the review's BLOCK.

- Backend: `/home/ktsg/school/cs160/final-project/cs160-delightfully-ai`, branch
  `uv-fastapi`. The source follow-up commit is
  **`99720a78ccc058a568f6d4723d8f95473be342fb`**, parent
  **`1267f61edca5ec2b45f6a2faa2bd66cc5a9014d3`**. Title:
  `fix: enforce full-source token coverage in numeric citations`.
  Earlier original commit `fb8808a5c2580b05eebc2854970131fdd7146c18` is preserved.
- Desktop: sibling `/home/ktsg/school/cs160/final-project/delightfully-desktop`,
  branch `poc`, documentation follow-up
  **`deab74f7a1f4ccb3b7b1950cbf9dd0bad7f8976f`**, parent
  **`f7aa167bf95bc733b49cedb931280c385f2d528a`**; original `60108f9` remains.
- Both checkouts were clean before the source follow-up. Earlier original/fix
  commits remain unchanged. The user explicitly authorized staging/local commits
  for that follow-up only; no branch switch/reset/clean/stash/amend/push/deploy,
  and no further automatic commits. No other workers own either tree;
  generated/private artifacts stay ignored.
- The source follow-up changed `app/checks.py`, regressions in `tests/test_checks.py`
  and `tests/test_pipeline.py`, and contract/README/CLAUDE/verification/plan/single
  HANDOFF state. Its desktop changes were README and verification documentation
  only; no desktop runtime, tests, configuration or resource changes. The later
  README reorganization described above changes documentation only.
- Read `../AGENTS.md`, `CLAUDE.md`, [backend guide](backend-guide.md), current
  verification documents, [protocol contract](poc-contract.md), and the follow-up
  section in the saved [Opus fix plan](superpowers/plans/2026-10-28-opus-adversarial-fixes.md).
  Do not restart old automatic implementation/foundation workflows.

**Important artifact boundary:** immutable backend **r9 and the existing desktop
package do not contain this new citation-boundary fix**. They are unchanged,
previously verified artifacts with the pre-follow-up implementation. Do not claim
that current source matches their bytecode or that their prior smoke evidence
verifies the source follow-up. No rebuild/staging/install/smoke was performed.

## Independent review and corrected findings

One native reviewer used the approved exact model `openrouter/openai/gpt-6.1-sol`.
No CLI/model fallback, new implementation workers or review loop was launched.
Its tools were read/search-only; the supervisor supplied complete committed diffs
and initial/final ref/parent/branch/clean-status snapshots. Reviewer source analysis
is independent; Git capture is supervisor evidence. The reviewer ran no commands,
tests, API calls, GUI, model inference or fixes.

Full review report:
`/home/ktsg/.pi/agent/sessions/--home-ktsg-school-cs160-final-project-cs160-delightfully-ai--/subagent-artifacts/outputs/1a70417a-27f8-4483-9253-892577e3c6b4/reviews/gpt-6.1-sol-final-committed-opus-fixes-review.md`.
Supervisor-supplied diff/metadata artifacts:
`/tmp/delightfully-final-review-1a70417a-cKXNAT/` (temporary, not durable authority).

### P1 — surviving B-P1-1 / complete-identifier B-P2-4

A valid citation could select only `4 quarts` from inside source `4.4 quarts`,
or `12` from `M12`, so tokenizing the sliced evidence manufactured a matching
shorter atom. The in-memory pipeline regression reproduced a wrong `9 ft-lb`
answer becoming PASS from a valid suffix citation inside fictional `7.9 ft-lb`.

`app/checks.py` now tokenizes the **full original source**, requiring a supporting
citation range to cover the entire numeric/identifier atom and any unit supplied
by the answer. A bare atom may omit the source unit when the answer omits it.
Citation text/ranges and wire fields remain exact and unchanged. Each contributing
native block still needs its own complete supporting evidence, in citation/quantity
order; partial spans cannot assemble a new atom/unit or borrow another block's
support. Finite numeric/context grammar remains conservative, not universal NLP
or safety certification.

Three new checks tests cover eight invalid decimal/code/sign/unit slices, six
complete narrow-citation controls, and native-block/partial-citation isolation.
One in-memory real-pipeline/FTS/logging regression proves two blocked drafts,
FAIL/verbatim source, no verifier submission and retained usage. No external
model/provider is used by these regressions.

### P2 — desktop README identity/count inconsistency

The desktop README section now names the **final supervisor** desktop deb/build
manifest hashes below and **35 unique Rust tests**, not the earlier worker
package/count. No rebuild is needed to correct the prose; the backend follow-up
still requires a future separately authorized package revision to be distributed.

### Follow-up exit correction

The reviewer inspected the final registered Tauri ExitRequested/Exit callbacks,
Acquire/Release completion signal, background cleanup and
`completed_cleanup_allows_the_follow_up_exit_request`. It found that duplicates
wait during cleanup and the follow-up exit is allowed after completion. This is
source/regression quality evidence, not actual GUI/window-close execution. No
additional exit or desktop runtime changes were made in this follow-up.

Other original corrections were supported at source/regression-inspection level;
the full review and both verification matrices preserve their individual IDs.
The earlier Opus HTTP402/native-unavailable statements describe history: native
GPT-6.1-sol review has now completed, but its BLOCK verdict is not retroactively
converted into acceptance by these supervisor fixes.

## Recorded source-follow-up verification (not rerun for README reorganization)

Selected existing interpreter: CPython **3.13.15**, SQLite **3.53.1**, FTS5 checked.
No dependency installation/sync or vendor keys required.

| Command/check | Actual result |
| --- | --- |
| `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_checks tests.test_pipeline.PipelineTests.test_mid_token_citation_is_blocked_before_semantic_verification` before runtime fix | **RED: 18 tests, 9 failures**, no errors; eight valid citation-slice subcases plus pipeline PASS instead of FAIL |
| `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_checks tests.test_pipeline` after fix | **44 tests / 0.742 s / OK** |
| `.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -t .` | **198 tests / 21.261 s / OK**, no skips (fresh pre-commit run; prior post-format run 21.791 s) |
| Configured Ruff/Ty LSP on the three changed Python files | Ruff 0 diagnostics; Ty 0 errors/warnings, six unused test-fixture-parameter hints |

Ruff/Ty CLI checks and `ruff format --check` pass on all three changed Python
files; `git diff --check` passes in both repositories. Two initial wrapping-only
Ruff findings were corrected before the final full suite/diagnostics. Exact
commands/results are recorded in `docs/verification.md`.
These are offline tests with in-memory/loopback fake boundaries and disposable
data, not live application API or evaluation calls. Desktop suites, builds,
packaged/native-host/audio/GUI smokes and old completed workflows were not rerun.

## Existing artifacts — unchanged, pre-citation-boundary follow-up

| Item | Existing identity |
| --- | --- |
| Backend manifest | `/home/ktsg/.local/share/delightfully-poc/artifacts/backend-application-linux-x86_64-r9/manifest.json` |
| Backend manifest SHA256 | `2afdb73a881908f5f97e0bd21c9b299bcb52f9877b0eed07a7924a4345d0e355` |
| Backend executable SHA256 | `19f94bef4d3b35a2144030a3f10bc9c2b11bc6f8b3a55b831046ea766a616a99` |
| Whole backend onedir | Adjacent `dist/delightfully-backend/`, 240 files; complete `_internal/` mandatory |
| Desktop executable | `../delightfully-desktop/src-tauri/target/release/delightfully-desktop`, SHA256 `236bc6ab29c5a49a9fb5e32c8de814d3be42931ff44f5ebd82c5fa077a622126` |
| Desktop deb | `../delightfully-desktop/src-tauri/target/release/bundle/deb/Delightfully POC_0.1.0_amd64.deb`, SHA256 `afc31560b28955e037312ca6071d51d735c4c0ce05769ad5c95f49a7a787e76f` |
| Desktop build manifest | `../delightfully-desktop/src-tauri/target/release/build-manifest.json`, SHA256 `e062e7b98b16bd6d2ccfd1bf7aa13d293549d282f5ffc0f6f9a3c22f9bdb65e7` |

Prior recorded r9 evidence: 194 offline tests; 54 Vitest + 5 script tests, 35 unique
Rust tests, 4 browser/mock E2Es; read-only extracted 240 backend paths + manifest,
878 notices and 50 public build inputs; bytecode/source identity **at that earlier
checkpoint**; real Rust-host default/model-present synthetic non-speech rejection,
ready-only stdout, normal stop/reap and parent SIGKILL/EOF. These checks were not
repeated or relabelled as proof of the new source. Both repositories' verification
documents retain the actual historical commands, hashes, limits and findings.

Existing approved model remains outside Git/package:
`/home/ktsg/.local/share/delightfully-poc/models/ggml-base.en.bin`, SHA256
`a03779c86df3323075f5e796cb2ce5029f00ec8869eee3fdfb897afe36c6d002`,
147,964,211 bytes, upstream revision `5359861c739e955e79d9a303bcbc70fb988958b1`.
It was not loaded, copied, provisioned or downloaded for this follow-up.

## Spending, privacy and remaining gates

- **ZERO new application/vendor/eval calls.** Historical spend remains **USD
  0.000413734 actual / six attempts / USD 0.06 conservative reservation**. Paid
  calls stay stopped; unused historical authorization is not new permission.
  Review-provider quota is separate; no billing/key/limit changes occurred.
- Never read/print `.env`, credentials, held-out text or real worker audio. No
  uploads, new models/browser/global installs, deployment or research integration.
- Preserve exact direct Jev `jev-1.13.0`, OR request `typesafe/jev-1.13` / expected
  `typesafe/jev-1.13-20260917`, direct Claude pin, and separately approved mutable
  `anthropic/claude-haiku-5.5` OR alias. No normalization/fallback/substitution.
- Synthetic corpus values are invented. Citation/source/automated verification
  does not make them real maintenance guidance or safety certification.
- User authorized these two fixes and subsequently the two drafted local commits,
  not automatic new review/build/live loops or further commits. If requested,
  obtain fresh independent review of this follow-up. A
  future package needs the next unused immutable outside-checkout revision and
  complete staging/integrity verification; never overwrite r9 or older builds.
- Physical GUI/Tauri IPC/microphone/consented speech/window close, macOS/Metal and
  other-Linux portability remain unverified. Historical normal live FAIL and
  unreached verifier cause/compatibility remain unresolved. No offline fix is a
  live-success claim.
- Seven upstream notice-file gaps/legal redistribution audit remain open; unsigned
  uninstalled packages are not release clearance. Existing Rust/frontend LSP gaps
  are not closed by Python diagnostics or historical CLI checks.
- Original human research/consent/labels/recordings/split/freeze/grading and shared
  branch coordination remain separate. No research payloads or results changed.

## Historical research block (verbatim retained from pre-existing local handoff)

## Original milestone-2 research work: historical recorded state

The previous handoff, dated 2026-10-16, recorded milestone 2 on the separate `milestone-2` branch:

- 131 passages in 16 documents: 15 synthetic documents plus a real OSHA bulletin with pinned source provenance.
- A 175-question pool, including 25 milestone-1 rows, with 79 new questions written blind by a local model.
- Paraphrase checks and a salted split/lock implementation; the split had not been locked.
- `evals/m2_check.py`, a free keyword/status/sample check, and 8 source-anchor questions.
- Human label checks, the split word/lock, source-anchor review, and 10 recordings remained outstanding.
- Historical tests: 160 tests with one skip on milestone-2, and 79 tests on main. **Not rerun in this session.**

The current local remote-tracking tree has been inspected by filename, not by reading held-out questions. Do not assume human steps are still incomplete without checking the actual artifacts on an authorized pickup; do not assume they have been completed either.

### Historical findings, not current results

The recorded keyword-only check on the pre-split pool, with vehicle words removed, found the correct passage in the top 12 for 116/140 answerable rows, including 43/63 paraphrases. Milestone 1 recorded 20/20 top-12 recall on its smaller set and Jev picking correctly on 19/20 answerable rows. These are synthetic/small, corpus-author-labeled engineering results with substantial authorship limitations, not real-world safety or user evidence. Preserve the original result files and denominators; do not reuse the numbers as newly verified claims.

## Consolidated research-closure checklist

These steps remain separate from application implementation. Any teammate with access may take an appropriate human step after coordinating ownership; do not make all coding wait for Travis or fabricate his participation.

1. **Coordinate the shared branch and team input.** Claim a step in the group chat before editing shared research artifacts. Confirm the team's remaining questions and the deadline for teammate-authored questions. The user's instruction to continue this POC does not settle the team's real user group or research direction.
2. **Teammate questions, if collected.** Writers see only allowed titles/headings; someone else labels against the corpus. Preserve writer labels/quotas and do not rewrite blind text to make it pass. Must precede the lock.
3. **Human label sample.** On the appropriate coordinated research branch, run `python -m evals.m2_check --sample <human word>` once. Record the 20 verdicts as originally given, with attribution, before fixing labels. Rerolling for a convenient sample defeats the check.
4. **Lock once.** Only after the prerequisites and required recorded review, use the second human-supplied word with `python -m evals.split <word>`. Do not generate a substitute word or relock because the result is inconvenient.
5. **Human source-anchor review.** Check all 8 anchor answers against the actual OSHA PDF, with name/date; failed rows must be corrected/dropped and checked again. Preserve source URL/retrieval date/hash and distinguish this real document from synthetic corpus files.
6. **Recordings.** Ten consented questions from the allowed title list and a manifest. Audio stays local and ignored; do not upload it to vendors or manufacture a manifest that claims recordings exist.
7. **Later approved dev/final evaluations.** Preserve comparative arms, planted defects, baselines, error reporting/intervals, split/freeze guards, named human grading, and the one predeclared held-out scoring session. These need their own prerequisites and spending approval. Report POC readiness separately from research closure.

See [`superpowers/plans/2026-10-09-milestone-2-corpus-and-question-sets.md`](superpowers/plans/2026-10-09-milestone-2-corpus-and-question-sets.md) for the original detailed artifact formats. Historical Tasks 1-7 were reported done, 8 partly done, 9-10 awaiting human work, and 11 not started. Verify before repeating that as current status.

### Integrity rules and known dead ends to preserve

- Do not run `evals.blind` again: three recorded batches were already run and later batches mostly repeated questions. Do not inspect blind/held-out question text for tuning.
- Do not loosen the paraphrase rule or exempt list to improve scores. The exempt list is hand-maintained and has no verbs for a reason.
- Every vehicle-specific question must name its vehicle; on-topic unanswerable questions do so at comparable rates. Do not create a label shortcut.
- A question with multiple valid passages keeps multiple gold IDs. Positional IDs can change after headings move; preserve corpus hashes and check references.
- The split uses a word supplied after the pool is final; milestone-1 rows are always dev. Preserve locked corpus/exempt/test hashes and the freeze gate.
- The OSHA PDF's recorded source hash begins `e1d617cf6a59`; use the actual pinned test/source for a full verification. Plain pdftotext interleaved its columns, and scripted OSHA downloads previously returned 403; do not silently replace the stored source.
- Historical shared-doc coordination kept README, CLAUDE, and docs identical on main and milestone-2 through coordinated commits/cherry-picks. This planning-only update is local on uv-fastapi, uncommitted and unsynchronized. Do not automatically commit it, switch branches, cherry-pick, or bypass the owners' coordination rules.

## Completion categories remain separate

Independent review completed with BLOCK; its two actionable findings now have
supervisor source/test/documentation corrections. Follow-up independent acceptance
and packaging are not performed. Physical GUI/audio, live generated/verifier
compatibility, legal release and original human research remain explicitly open.
