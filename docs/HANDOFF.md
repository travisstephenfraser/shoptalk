# Delightfully.ai — r7 desktop POC: offline/headless integration verified

_Last updated: 2026-10-28 PDT, for the user-requested local commits after supervisor verification._

This is the **single handoff**. The user explicitly resumed the 2026-10-27 pause.
Application r7 is now integrated into the Linux desktop package, and the fresh
source review's three consequential findings have regression-first fixes.
**This is bounded offline/headless acceptance, not GUI/audio/live-model/research
or release completion.** The original research/history/integrity block is retained
verbatim below; its old checkpoint wording does not override this current section.

## Start here / preserve both local POC commits

- Backend: `/home/ktsg/school/cs160/final-project/cs160-delightfully-ai`, branch
  `uv-fastapi`. The backend POC commit containing this handoff has parent
  `6895d0d9596c35bed87908fe38277d814f005609`; use `git log -1` / `git rev-parse HEAD`
  for its exact current ID. All pre-existing implementation is preserved, including
  the resume's new `tests/test_pipeline_native_citations.py` regression file.
- Desktop: sibling `/home/ktsg/school/cs160/final-project/delightfully-desktop`,
  branch `poc`, initial commit **`60108f9ee4b261cab11bf90650183f2c1077544d`**
  (`feat: add Svelte and Tauri desktop Q&A POC`). All 51 original source/config/
  test/docs paths are now tracked. Generated resources/builds remain ignored.
- The user explicitly requested **“make commits”** after reviewing the two draft
  messages. Each repository has its own local POC commit; do not interpret earlier
  uncommitted checkpoint statements as instructions to undo those commits.
  **No push, branch switch, reset/clean/stash, history rewriting, installation or
  deployment.** Secrets, models, recordings, databases and generated packages are
  not committed. No author identity/configuration or remote settings were changed.
- Read `../AGENTS.md`, `CLAUDE.md`, the saved
  [plan](superpowers/plans/2026-10-27-disposable-desktop-poc.md) and
  [execution prompt](superpowers/plans/2026-10-27-disposable-desktop-poc-execution-prompt.md),
  [contract](poc-contract.md), [backend verification](verification.md), and desktop
  README / `docs/verification.md`. This handoff's permission history supersedes
  stale planning-only/no-implementation/zero-budget/pause prose in older sources.
- The original automatic workflow `25fe7a56-4f89-48d5-af39-4f17ae60af34` remains
  stopped and must not be restarted. Completed foundation work was not repeated.
  Bounded resume workflow `0b1c1e8a-ae48-4a59-acbb-bbeab6982893` and its retained
  backend/desktop fix continuations returned. No worker owns either tree now.
- Initial resume dispatch `d0c6ad97-3942-4b1c-a737-803119aac529` failed before
  child launch: worker scope rejected `openrouter/openai/gpt-6-luna` and allowed
  only `openrouter/openai/gpt-6.1-sol`. Neither tree changed; the supervisor
  reported it, verified source hashes and retried once through the same native
  subagent mechanism using the allowed model. No alternate CLI/workflow fallback.

## Authority and spending: unchanged boundaries

Implementation in both repositories, bounded delegation, project-local dependencies/
native builds, and ONE pinned/checksummed base.en download were authorized. The
model was already provisioned before this resume; **no new downloads or paid calls**
were made. Delegation used at most one writer per repository and two concurrent
implementation workers, no child delegation, and one fresh read-only source review.
The supervisor owns final acceptance; child reports are evidence, not authority.

- Historical application-smoke authorization: **USD 1 TOTAL**, not renewed on resume.
  Known spent **USD 0.000413734**, six HTTP attempts; conservative cumulative
  reservation **USD 0.06**. These totals are unchanged. **Paid calls remain stopped.**
  Unspent budget is not permission to chase a passing normal answer, run paid
  research evaluation, change model/provider, or let desktop/reviewer spend.
- Exact direct Jev pin is `jev-1.13.0`; OpenRouter request `typesafe/jev-1.13`
  expects exact `typesafe/jev-1.13-20260917`. OpenRouter Haiku is the separately
  approved **mutable alias** request/expected `anthropic/claude-haiku-5.5`, not the
  rejected dated snapshot. No ID normalization or silent fallback.
- `.env` remains ignored/mode `0600`; no credentials were read or printed on resume.
  Sidecar does not search cwd for dotenv. Real packaged tests use **empty** keys,
  NONE/setup-error/cancel paths, not normal vendor asks with dummy credentials.
- No push/deployment/signing, global/privileged install, extra model/browser download,
  automatic shared milestone-2 integration, held-out tuning, workplace upload or
  fabricated consent/recording/labels/grading. Research gates remain separate below.

## What changed after the pause

1. **Checkpoint reverified:** supervisor reran the original 151-test suite
   (14.956 s), verified all 240 r5 manifest paths, and confirmed corpus/prompts
   matched checkout. No interrupted/truncated source write was found.
2. **Offline normal-answer diagnosis:** realistic native Messages responses split
   cited words from uncited whitespace/terminal punctuation. Previously valid
   fixtures exhausted both drafts without reaching verification; block boundaries
   also fragmented verifier claims. Complete sentence claims now retain their
   exact evidence; only whitespace/`.?!`-only blocks may omit citations. Quantities
   remain checked against each contributing block's own evidence. New real-client/
   loopback-HTTP tests cover PASS/RERUN_PASS, strict models and planted failures.
   Persistent `draft_checks` stores only attempt/block counts and blocker codes,
   never raw questions/drafts/answers/keys/audio. This produced immutable r6.
   **Historical live draft causes remain unknown; this is not a live fix claim.**
3. **Actual application integration:** desktop integrity-staged the whole r5, then
   r6, replacing the health-only foundation. Focused real Rust-host tests preceded
   full checks/builds; application capability/index/NONE/errors were proved with
   empty credentials. Final package now uses r7, not those earlier revisions.
4. **Fresh source-only review:** the `reviewer` agent (not the dedicated
   `adversarial-reviewer`) had no command-execution tools and did not rerun tests
   or rehash artifacts. It identified three P1s; the supervisor
   independently reproduced each offline before authorizing one test-first fix pass:
   - Whole-job pad procedures were quoted for unsupported hose or Toyota Corolla
     requests. Whole-document expansion now requires positive selected-title
     component/side binding and permits only that title/vehicle plus a small fixed
     request vocabulary. Unknown/insufficient job context returns NONE. Valid pad
     procedure quotes and ordinary detail behavior remain covered. This strict
     fixed-corpus guard may refuse valid paraphrases; ordinary generated-detail
     context checks are not comprehensive vehicle/component recognition.
   - Cancel received before Python `_begin` was forgotten, allowing all model
     stages despite UI suppression. UUID-isolated pending cancellation now survives
     registration; deterministic Ask/transcribe barriers prove zero model stages.
   - Thirteen through nineteen escaped the spelled/digit checks. All seven now
     deterministically block before verification, retaining clean-digit acceptance.
5. **Final r7 reconciliation:** desktop updated native tests/probe/harness for the
   changed cancel acknowledgement, observed an intentional RED against r6, then
   staged/rebuilt r7 and repeated actual-host/read-only extraction proofs. No
   production desktop UI/Rust boundary or protocol-v1 wire fields changed.
6. **Supervisor acceptance:** independently reran full backend/desktop/native/browser
   suites, real packaged backend and freshly extracted read-only desktop resources;
   rehashed every resource and build input. Three P1 regressions pass; no second
   review/spend loop. Minor provider-centric missing-local-model recovery wording
   is **deferred**: it fails safely but points to provider Setup rather than model
   provisioning/restart. No broad cleanup or speculative abstractions were added.

### Important cancellation acknowledgement change

Protocol-v1 fields remain unchanged, but unknown UUID `/cancel` may now return
**true**, reserving that exact future operation before registration. At most
**1024 unmatched UUIDs per process**, no TTL/eviction; accepted reservations cannot
silently expire. Registration consumes a slot and sets that operation's event.
Existing busy/shutdown/replay rejections still apply; no model stages start.
Accepted cancellation is idempotent, including after completion; other UUIDs cannot
cancel active work. Completed-uncancelled IDs, full pending capacity or shutdown
rejecting a new reservation return **false**, not accepted cancellation. Active
cancellation needs no pending slot. State is session-only, lost at process exit;
used UUIDs remain non-replayable via metadata logs. Reservations alone create no
operation/log row. See `docs/poc-contract.md` for full semantics. Cancellation
cannot refund or reverse an already submitted vendor request.

## Current artifacts — use complete application r7

| Item | Location / exact identity |
| --- | --- |
| Backend manifest | `/home/ktsg/.local/share/delightfully-poc/artifacts/backend-application-linux-x86_64-r7/manifest.json` |
| Manifest SHA256 | `9a5389b22f55bc25669c4ceb20283b24810bbf433f4dbd573a2f176481b5e0aa` |
| Complete backend onedir | Adjacent `dist/delightfully-backend/`; executable **and all `_internal/`** mandatory; **240 paths**, approximately 94 MiB on disk |
| Backend executable SHA256 | `4ef15d4e6b892d1db9d70056846782f26716a99bdf87e770151b2043c0759eb4` |
| Desktop staged resources | `../delightfully-desktop/src-tauri/resources/backend/`, same full manifest/hash identity; ignored |
| Linux desktop executable | `../delightfully-desktop/src-tauri/target/release/delightfully-desktop`, 13,574,800 bytes, SHA256 `2bc8446f7dcad2a52c3a761304826b4e00541bf18188f027e264b604b07ee157` |
| Linux deb | `../delightfully-desktop/src-tauri/target/release/bundle/deb/Delightfully POC_0.1.0_amd64.deb`, 52,103,708 bytes, SHA256 `4e2f91f4ed6f416bd48d2b4952e5d44809b46b54edf229499c7b1e6df530da3f` |
| Desktop build manifest | `../delightfully-desktop/src-tauri/target/release/build-manifest.json`, SHA256 `a644549d08574fc926a7ac980721444d96768be3939087af8a457d0684763e16` |

R5/r6 and earlier artifacts remain immutable/superseded, not overwritten. All
source/staged/extracted 240 backend paths + manifest and 878 desktop-notice files
match. Extracted resources are read-only. Desktop package ELF differs from loose
ELF only by Tauri's exact `__TAURI_BUNDLE_TYPE_VAR_UNK`→`..._DEB` marker; resources/
deb hashes, not the unchanged loose desktop ELF, distinguish r7. No model, `.env`,
recording, evaluation/test corpus or database is bundled. All shipped demo corpus
values remain **invented**, not maintenance guidance or safety certification.

Approved base.en remains at
`/home/ktsg/.local/share/delightfully-poc/models/ggml-base.en.bin`, 147,964,211 bytes,
SHA256 `a03779c86df3323075f5e796cb2ce5029f00ec8869eee3fdfb897afe36c6d002`,
upstream revision `5359861c739e955e79d9a303bcbc70fb988958b1`. No implicit download.
Desktop did not provision a second copy; its fixed app-data path/provisioning
commands are in its README. Missing voice setup leaves typed entry usable.

## Four evidence categories — do not conflate

### 1. Offline implementation: verified

Supervisor fresh commands:

- `uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t .`
  → supervisor **169 tests, 19.742 s, OK, no skips**, and a fresh pre-commit repeat
  **169 tests, 20.091 s, OK, no skips**. Worker recorded intended RED→GREEN before
  packaging; its final full run was 169 / 18.906 s.
- Desktop `pnpm check`, `pnpm test`, `pnpm test:native`, `pnpm test:host`
  → **0 Svelte errors/warnings; 31 Vitest + 4 staging + 26 Rust tests passed**;
  real compiled Rust-host checks pass. All were rerun successfully before the local
  commits; all 51 desktop source paths retained.
- `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=/home/ktsg/.cache/ms-playwright/chromium-1248/chrome-linux64/chrome pnpm test:e2e`
  → **4 browser/mock E2Es passed**, including the fresh pre-commit repeat.
  Screenshot visually inspected: explicit DEMO,
  synthetic warnings, transcript review/separate Ask and incomplete cost labels.
- Configured Ruff/Ty `lsp_diagnostics` on eight changed Python files: no errors/
  warnings; Ruff zero diagnostics, Ty 12 hints. Worker CLI formatting/lint/type
  checks and actual LSP checks passed. Frontend/Rust LSP availability remains a gap;
  Svelte-check/tsc/Clippy are not relabelled LSP evidence.
- Worker full `pnpm build`, Rust fmt/Clippy, notices, `pnpm tauri build -- --locked`,
  `pnpm manifest:build` passed. Supervisor independently checked current artifact/
  public-input hashes, not relabelled those builds as supervisor-run.

### 2. Packaged desktop/audio: Linux headless verified; GUI/speech open

Supervisor reran backend `scripts/verify_packaged_backend.py` on read-only r7 and
freshly extracted the deb, made it read-only, then ran desktop
`scripts/verify_native_host.py` with compiled `backend_probe` against the extracted
full onedir. PASS: unrelated cwd, no Python on native host PATH, invalid PYTHONHOME,
trap dotenv/inherited settings ignored, private bootstrap/auth, real index/NONE,
missing-key/model errors, cancel before registration with no usage, five metadata-
only rows, unrelated DB preservation, normal stop/reap and parent SIGKILL/backend
EOF exit 0. No bundle mutation. Python orchestrates the Rust probe only; no claim
that Python is physically uninstalled.

Worker separately proved real packaged local base.en CPU inference on **synthetic
DC PCM**, yielding expected non-speech rejection 422, cold/warm **1202.8/872.4 ms**.
No usable transcript, physical microphone or human-speech accuracy evidence.
Actual earlier r5 and foundation Tauri launches failed **GTK init / exit 101**,
no display. No r7 GUI reattempt; no GUI IPC/window-close/mic success fabricated.
Linux x86-64 / Fedora kernel 7.2.13 / glibc 2.43 only. CPython 3.13.15,
PyInstaller 6.22.3, pywhispercpp 1.5.1; desktop Node 26.13.0, pnpm 12.15.0,
Rust/cargo 1.99.1. No macOS/Metal or other-Linux portability evidence.

### 3. Live providers: historical partial evidence only; zero new calls

Exact OpenRouter Jev, no-candidate NONE (zero calls) and hazard QUOTED passed in
historical smoke. Initial dated Haiku identity was correctly rejected; the distinct
approved mutable alias matched identity but both normal drafts were blocked,
returning **FAIL/verbatim unconfirmed**, not PASS. Verifier was not reached. Raw
historical drafts/reasons were not retained and old temporary evidence is absent.
Do not attribute that FAIL to the offline bug or claim generated citation/verifier,
direct/mixed live parity or accuracy proved. Spending remains as above; stop paid
calls unless separately directed through the recorded gates.

### 4. Original research: unchanged, not closed by application work

No research artifacts/labels/results/corpus, split/freeze, human grading, recordings,
consent or branch integration changed. Consolidated human checklist is below.
Synthetic single-author fixtures and same-family model review are engineering
evidence, not user research or real-world safety evidence.

## Reproduce / next steps

```bash
# Backend, from this repository (dependencies already provisioned locally):
uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t .
uv run --locked python -W error::ResourceWarning scripts/verify_packaged_backend.py \
  /home/ktsg/.local/share/delightfully-poc/artifacts/backend-application-linux-x86_64-r7/dist/delightfully-backend/delightfully-backend

# Desktop; current complete r7 is already staged:
cd ../delightfully-desktop
pnpm check
pnpm test
pnpm test:native
pnpm test:host
# On a GUI-equipped host, setup/empty credentials first; NOT verified here:
pnpm tauri dev
```

Cold setup/build instructions are in both READMEs and verification files. A future
backend rebuild must use a **new** outside-checkout output revision, never overwrite
r7 or a running installation. Then integrity-stage its whole manifest/onedir via
`pnpm stage:backend /absolute/new/manifest.json` and reverify. Normal startup requires
private first-line stdin bootstrap/open parent pipe, not credentials in argv.
Do not launch paid `evals.first_signal` as a setup/smoke shortcut.

Remaining external/human actions are consolidated here and in the research list:

1. On an authorized display/device-equipped host, verify actual native GUI/IPC,
   mic permissions, consented speech → transcript correction → separate Ask,
   cancellation/window close and local-model recovery. Provision only the existing
   approved model following desktop README; typed setup works without it.
2. Keep live normal-generation/verifier compatibility unresolved. Any future
   synthetic live diagnosis needs explicit renewed direction within recorded
   cumulative permissions; use privacy-safe blocker metadata, exact profiles and
   native citations. No automatic paid retry/evaluation/model substitution.
3. Verify macOS/Metal or other Linux portability only with real target access;
   do not infer support from this host.
4. Before any redistribution/release, resolve the seven documented upstream
   notice-file gaps and legal audit; local unsigned package is not release clearance.
5. If development continues, address the deferred minor local-model recovery text
   with an operation-specific regression; preserve conservative checks and pending-
   cancellation capacity/acknowledgement limits. No unrelated feature work assumed.
6. Coordinate and complete original human research steps below. Do not block
   unrelated permitted code work on unavailable research or invent completion.

All worker and supervisor evidence summaries are durable in both verification
files and this handoff. Extra logs/screenshots live under
`/tmp/delightfully-poc-resume-20261028/`, pre-commit logs under
`/tmp/delightfully-poc-commit-20261028/`, and retained subagent artifacts; these are
supporting evidence, not durable authority or permission to rerun old scripts.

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

Current offline/code/headless packaged integration is accepted after source review,
regression-first fixes and independent supervisor tests/hashes. This does not grant
GUI/audio, live generated/verifier, release or original human research completion.
