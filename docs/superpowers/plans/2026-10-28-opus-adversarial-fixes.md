# Opus Adversarial Findings Fix Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use the authorized bounded subagent-driven approach, or executing-plans if inline execution is needed. Steps use checkboxes; do not rerun the old automatic workflow or foundation tasks.

**Goal:** Resolve all actionable findings from the two Opus HIGH reviews, including low-priority observations and useful missing-test corrections, without weakening conservative checks or fabricating external verification.

**Architecture:** Keep the existing Python/SQLite/FastAPI sidecar and separate Svelte/Tauri host. One sustained backend writer and one desktop writer implement regression-first corrections; desktop then consumes the new immutable backend artifact. Supervisor owns integration decisions, the single HANDOFF, and acceptance; a fresh read-only Opus HIGH pass checks the final fixes.

**Tech Stack:** Existing locked uv/CPython 3.13, unittest, stdlib HTTP, SQLite FTS5, pywhispercpp; Svelte 5/TypeScript/Vite, Tauri 2/Rust, pnpm/Vitest/Playwright. No new framework, model or provider.

**Spec:** User: “fix all findings”; `docs/poc-contract.md`, existing disposable-desktop POC plan/permission history and `docs/HANDOFF.md`. Review artifacts: session `7f650531-a454-4f14-a148-edba36f77cec`, `opus-high-backend-adversarial-review.md` and `opus-high-desktop-adversarial-review.md` under retained session outputs. Historical `docs/design.md` applies except for explicit POC decisions.

## Original execution ledger — pre-independent-review checkpoint (2026-10-29)

The following package/test records describe the committed pre-follow-up source.
Immutable r9 no longer matches current `app/checks.py`; the later review and
user-authorized source fixes are recorded in the follow-up section below.

- Tasks 1–3: backend findings implemented, regression-first; supervisor full suite **194 / 21.871 s / OK**. Complete immutable r9 (r8 superseded without mutation) matches current app bytecode and all bundled resources.
- Task 4: desktop findings implemented; supervisor additionally found/fixed the cleanup follow-up exit veto via meaningful RED→GREEN. Final totals **54 Vitest + 5 script + 35 unique Rust + 4 browser/mock E2Es**; check/Clippy/build pass.
- Task 5 implementation/package/supervisor checks: complete. Current desktop rebuilt after exit correction; exact read-only extracted r9/default/model-present/native-lifecycle/resource/public-input proofs pass. Both verification documents and single HANDOFF are current; original research block preserved verbatim.
- Opus HIGH originally failed HTTP402. Native GPT-6.1-sol review subsequently completed against backend `1267f61` / desktop `f7aa167` with **BLOCK**, not acceptance. Follow-up fixes below have supervisor regression evidence only; no new independent acceptance or package rebuild.
- Original commits preserved; the user subsequently requested the drafted local fix commits on 2026-10-29. Fresh pre-commit repeats passed (194 backend/21.141 s,54 Vitest+5 script+35 unique Rust+4 browser); committing does not close the independent-review gate. Zero new application calls/downloads, no push/deploy/research changes. Full finding→test and non-code/external rulings are in both `docs/verification.md` files and HANDOFF. Ephemeral old worker helpers disappeared; final checks were reconstructed, not inferred.

## Independent-review follow-up — 2026-10-29

The user requested “apply fixes” after the native GPT-6.1-sol final review of
backend `1267f61` and desktop `f7aa167`. This is a bounded inline follow-up, not a
restart of implementation/foundation workflows. Preserve both commits. The user
subsequently approved the drafted local commits with “make commits”: desktop docs
are `deab74f` (parent `f7aa167`); this backend commit has parent `1267f61`. No push,
download, application/vendor smoke, billing change or artifact rebuild is
authorized. The source-only review completed but **blocked acceptance**:
B-P1-1/B-P2-4 still allow valid mid-token citation slices; desktop README's current
identity/count section names the pre-exit-correction build. Review report:
`/home/ktsg/.pi/agent/sessions/--home-ktsg-school-cs160-final-project-cs160-delightfully-ai--/subagent-artifacts/outputs/1a70417a-27f8-4483-9253-892577e3c6b4/reviews/gpt-6.1-sol-final-committed-opus-fixes-review.md`.

- [x] Add failing checks and in-memory pipeline regressions for valid decimal/code
  citation suffixes/prefixes, source-unit coverage, complete-token controls and
  native-block evidence isolation; confirm deterministic rejection before verifier.
- [x] In `app/checks.py`, tokenize full original sources and require each supporting
  citation range to cover the complete atom and any unit claimed by the answer.
  Preserve citation wire fields, exact text/ranges, per-block order and interfaces.
- [x] Correct `../delightfully-desktop/README.md` current identities to final deb
  `afc31560b28955e037312ca6071d51d735c4c0ce05769ad5c95f49a7a787e76f`,
  build manifest `e062e7b98b16bd6d2ccfd1bf7aa13d293549d282f5ffc0f6f9a3c22f9bdb65e7`
  and 35 unique Rust tests. No desktop runtime change or prose-only tests.
- [x] Run focused and full backend offline tests, configured Python diagnostics and
  diff checks. RED: 18 tests / nine failures; GREEN: 44 focused tests; final full
  **198 / 21.791 s / OK**, no skips. Ruff/Ty CLI/format and both diff checks pass;
  configured Ruff/Ty LSP has no errors/warnings (six test-fixture hints). Current
  verification/HANDOFF/summaries record the result; r9 remains immutable and lacks
  this follow-up source fix. No packaged/live/GUI re-verification or new independent
  acceptance is inferred. A fresh pre-commit full repeat passed **198 / 21.261 s /
  OK**, no skips; Ruff/Ty/format and both diff checks also passed. No production
  code changed afterward; the user-requested commits do not close other gates.

## Global Constraints

- Start backend `uv-fastapi` at `fb8808a5c2580b05eebc2854970131fdd7146c18`, desktop `poc` at `60108f9ee4b261cab11bf90650183f2c1077544d`; preserve both commits and any user changes. No branch switches, reset, clean, stash, amend, push or deployment.
- User already authorized bounded implementation/delegation and project-local builds. At most two simultaneous implementation workers, one writer per repository, no child delegation. Supervisor alone edits HANDOFF/this plan. Workers leave changes unstaged/uncommitted; the user subsequently explicitly requested local fix commits after verification. No push is authorized.
- Zero application/vendor calls; historical actual USD 0.000413734 / six attempts / USD 0.06 reservation unchanged. Do not read `.env` or credentials. No paid research evaluation, extra model/browser download, global installation or real worker material.
- Preserve exact provider/model validation, thresholds, citation source offsets/text, synthetic warnings, metadata privacy, bounded input/deadlines and one regeneration. Tests use explicit fake/loopback providers only.
- Corpus, research question/result/lock files and provider selections stay unchanged. Do not inspect held-out questions or manufacture research closure.
- Preserve protocol-v1 HTTP fields. Native-only error codes may distinguish `cancelled_before_submit` and `stale_operation`; do not reinterpret a potentially billed stale/transport error as zero cost.
- Build next unused immutable backend revision (expected r8), never alter r7 or earlier artifacts. Stage the whole verified manifest/onedir, not just an executable.
- Report offline implementation, packaged headless/native audio, live providers and research separately. Missing GUI/mic/macOS/live compatibility/license audit is not a completed code fix.

## Review Focus

1. A decimal fragment, identifier fragment or unsupported quantity must not pass the numeric gate; clean exact quantities/citations must still pass (Task 1).
2. Cancellation and attempt ceilings must not start forbidden later stages, misreport acceptance or erase known/unknown usage (Tasks 2 and 4).
3. Hazard classification, model NONE and generic vehicle words must not expose a wrong or unsupported procedure (Task 2).
4. Native microphone permission must be narrowly scoped to the trusted main app; cost and cancellation UI must reflect real submission state (Task 4).
5. Final packaged code/resources must match current source and operate read-only outside checkout, including model-present host stdout/lifecycle checks (Task 5).

## Task 1 — Exact answer checks and provider citation projection (backend)

**Files:** `app/checks.py`, `app/pipeline.py`; `tests/test_checks.py`, `tests/test_pipeline.py`, `tests/test_pipeline_native_citations.py`.

**Interfaces:** Preserve `check_answer(content, sources) -> list[str]`, `answer_claims` and exact source formatting. Project only validated known fields into wire `Citation`; external additive metadata is not a wire-field migration.

- [x] RED: `4 quarts` vs `4.4 quarts`, `9` vs `7.9`, `30` vs `5W-30`, unsupported M12, Unicode fractions/digits, once/twice/dozen/ordinals, three newline/semicolon claims; verify controls with exact 4.4/5W-30/M12 and native block splits.
- [x] GREEN: exact complete quantity/identifier matching against each contributing block's own cited evidence; explicitly block unsupported numerical forms rather than ignoring them. Preserve order and native offsets. Use conservative sentence/claim boundaries including list/newline/semicolon cases; document false-refusal limits.
- [x] RED then GREEN: provider citation with extra `file_id: null` reaches PASS while invalid required index/title/range/text still fails; allowlist the actual wire fields only.
- [x] Run focused checks/native-citation/pipeline tests, then full suite; record counts and intended REDs.

**Covers:** B-P1-1, B-P2-1, B-P2-4, B-P3-4.

## Task 2 — Retry/accounting, context, refusal and atomic finalization (backend)

**Files:** `app/jev.py`, `app/operations.py`, `app/pipeline.py`, `app/services.py`, `app/request_log.py` only if necessary; associated tests.

**Interfaces:** Preserve services' ask/transcribe/cancel signatures and HTTP shapes. Every submitted vendor attempt must retain a usage record, even if unknown. Empty successful-response usage means no submitted vendor attempt. At most one retry, only temporary errors, within the shared total budget.

- [x] RED then GREEN: local first-attempt timeout followed by success under remaining budget; true total deadline/cancel/invalid reply never retries into success. Distinguish attempt ceiling from total expiration without extending the 12-second total.
- [x] RED then GREEN: temporary attempt followed by Invalid/Stopped retains both attempt placeholders; retain known usage.
- [x] RED then GREEN: side-ambiguous hazard classification selecting a non-hazard step returns NONE. Preserve appropriate actual-hazard quotation and warnings; apply ambiguity before procedural quotation.
- [x] RED then GREEN: “all the steps”, “the/my sedan”, named vehicle with genuinely shop-wide source; retain explicit wrong-vehicle/side refusals and whole-job positive binding.
- [x] RED then GREEN: explicit generation `NONE` produces NONE, not unconfirmed passage fallback; never treats malformed model output as NONE.
- [x] RED then GREEN: cancel accepted during final response/log boundary cannot return/log PASS. Finalize acceptance/result/log consistently under service ownership, or reject cancel after finalization. Preserve one-row cardinality, replay isolation and pending-worker busy lease; add transcription boundary coverage.
- [x] Run provider/pipeline/services/operations tests and full warnings-as-errors suite.

**Covers:** B-P2-2, B-P2-3, B-P3-1, B-P3-2, B-P3-3, B-P3-5 model-NONE observation.

## Task 3 — Boundary and stale-index observations (backend)

**Files:** `app/server.py`, `app/config.py`, `app/pipeline.py`, tests/config/server/services/sidecar; `docs/poc-contract.md`.

- [x] RED then GREEN: authenticated 404/405 use the stable sanitized error envelope (reuse an existing appropriate error code/status); unauthenticated routes still return 401 before body parsing.
- [x] RED then GREEN: an explicitly selected missing/unreadable dotenv path is a sanitized configuration/startup error. `dotenv_path=None` remains optional and never searches cwd. Update prior missing-explicit-file test/contract deliberately; no secret/path echo.
- [x] RED then GREEN: application-owned index identity includes parser/schema version as well as corpus hash; missing/stale version rebuilds only the index, preserving logs/unrelated DBs and chunk identities.
- [x] Full suite, configured diagnostics and current verification/README updates; create the next unused complete Linux bundle, rehash all paths and perform outside-checkout read-only/empty-key/synthetic-model smokes. Do not edit HANDOFF.

**Covers:** remaining B-P3-5 observations. Missing explicit dotenv now fails deliberately; absence of any selected file remains allowed.

## Task 4 — Native permissions, honest cost/cancel state, recovery and tests (desktop)

**Files:** `src-tauri/src/lib.rs`, `backend.rs`, `wire.rs`, small focused permission helper if needed; `src/App.svelte`, `ResultPanel.svelte`, `src/lib/cost.ts`, tests, README.

**Interfaces:** HTTP wire unchanged. `HostError.code` is native-only/string-typed; distinguish known local pre-submit cancellation from stale potentially billed results. Keep five narrow IPC commands; no arbitrary URL/path/process input.

- [x] RED then GREEN: permission decision allows only microphone for trusted local main webview; denies camera/display/geolocation/other windows/remote origins. Register with actual Tauri builder, compile desktop feature. Explicit Record is the Linux in-app consent gate; do not claim a system prompt or actual hardware proof.
- [x] RED then GREEN: every HTTP-200 `usage: []` is known zero; pre-work errors are known zero only where the native/backend contract guarantees no vendor submission. Transport/protocol/stale/host-unavailable remains unknown. A zero-cost first configuration failure must not permanently contaminate later known totals.
- [x] RED then GREEN: cancel response false shows lack-of-confirmation/billing warning; completion clears “waiting” text without showing stale content or losing known usage. Preserve epoch/generation guards.
- [x] Correct crash recovery to Restart backend (session retained), and transcribe-specific invalid input/model configuration recovery. Regression tests assert useful action and preserved typed fallback, not arbitrary backend message echo.
- [x] Correct README zeroization claim: selected native buffers zeroize, JS/IPC immutable copies are not guaranteed scrubbed. No prose-only tests.
- [x] Correct bootstrap timeout test name/claims to the readiness path it actually exercises; retain real timeout/cleanup coverage. Add native permission and missing cost cases as genuine behavioral tests.
- [x] Evaluate documented residuals: health hiccup must not immediately orphan/discard an otherwise live operation; slow configure must not block the GUI event-loop on exit; pre-submit cancellation must not leak unused reservation slots. Apply small regression-backed corrections where source proves them, otherwise record a precise ruling rather than speculative redesign.
- [x] Keep dev/install data sharing explicit in docs (no product requirement forces new data layout). Strengthen build manifest's public-input coverage to scripts/tests; make staging trust relative to the selected manifest explicit, with optional expected-hash validation if introduced and behavior tests. No false signature/release-trust claim.
- [x] Run full check/Vitest/staging/Rust/desktop-feature compile/Clippy; leave final packaging until the backend supplies its new verified bundle. Do not edit backend/HANDOFF.

**Covers:** D-P1-1, D-P2-1, D-P3-1 through D-P3-5; known local-model message seam; bootstrap test mislabel and actionable residual/test gaps. Legal/notice audits and physical GUI access remain external.

## Task 5 — Final package reconciliation, fresh review and supervisor acceptance

**Files:** desktop staging/host probes/build-manifest scripts and tests, both verification docs/READMEs; supervisor-owned `docs/HANDOFF.md` and this checklist.

- [x] Integrity-stage the complete next verified backend manifest. Focused actual Rust-host NONE/setup/error/cancel checks first, empty credentials only; then full desktop checks/tests/browser mocks/native/build/notices/manifest.
- [x] Extend headless Rust probe/harness with an explicit already-approved model path, no implicit copy/download. Real synthetic PCM must exercise lazy load/cold/warm or non-speech rejection while ready-only stdout and lifecycle remain intact. No human speech/GUI/mic claim.
- [x] Fresh extracted deb/read-only resources, no Python on native host PATH, separate app data, all resource and public build-input hashes checked. Never mutate a running installation or old immutable backend revisions.
- [x] One fresh read-only independent final review against both original reports and the fix matrix. After original Opus HTTP402, approved native GPT-6.1-sol reviewed final commits `1267f61` / `f7aa167` and returned **BLOCK** for the citation-boundary P1 and README-identity P2. Review performed, acceptance not granted. See follow-up above; no automatic extra review loop.
- [x] Supervisor reruns full suites/reproductions/diagnostics, inspects rendered browser output and artifact integrity, rewrites HANDOFF in place preserving original research/history/integrity block verbatim. No new commits/push unless requested.
- [x] Final report maps every finding to fixed test/evidence or an explicit non-code/external limitation. No blanket “all fixed” if anything actionable remains.

## Externally gated, not silently converted to implementation success

Physical GUI/IPC/microphone/human speech, macOS/Metal/other-Linux portability, live generated/verifier compatibility, seven upstream notice-file/legal-release gaps, and original human research remain open. The GIL concern was experimentally cleared by the reviewer and is not a finding. Trust is integrity relative to a selected local manifest, not a signed distribution chain. Already approved model path may be used only for local synthetic tests. No additional model or budget is authorized.
