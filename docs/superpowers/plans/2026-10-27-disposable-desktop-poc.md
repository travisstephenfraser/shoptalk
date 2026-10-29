# Disposable Desktop Q&A Proof-of-Concept Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` if delegation is explicitly authorized, or `superpowers:executing-plans` for inline execution. Implement task-by-task with the checkbox steps below. Saving this plan is not authorization to implement, delegate, spend money, download models, commit, push, or deploy.

**Goal:** Deliver a small, readable, intentionally replaceable desktop application that demonstrates typed and locally transcribed questions answered from the existing corpus, with sources, verification outcomes, timing, and cost.

**Architecture:** A separate Svelte/Tauri host owns the UI, session credentials, and a packaged Python/FastAPI sidecar. Reuse SQLite FTS5, Jev, Claude, and existing tests; complete the missing answer/verification pipeline. Use a maintained `whisper.cpp` binding for local transcription rather than building an inference service or custom native protocol.

**Tech Stack:** Python >=3.12, uv, SQLite FTS5, unittest, FastAPI, Uvicorn, whisper.cpp through a pinned binding (initial candidate: pywhispercpp), PyInstaller; Svelte 5, TypeScript, Vite, Tauri 2, pnpm, Rust.

**Spec:** The accepted POC specification in this file records the decisions made in the planning conversation. Read [CLAUDE.md](../../../CLAUDE.md), [HANDOFF.md](../../HANDOFF.md), and [design.md](../../design.md) as well. The historical design remains the source of pipeline/evaluation semantics except for the explicit changes recorded here. The workspace [AGENTS.md](../../../../AGENTS.md) and repository instructions still apply.

**Status:** Planning only, saved 2026-10-27. Implementation and execution method have not been authorized. The initial checkout is clean branch `uv-fastapi`, HEAD `6895d0d`. The separate desktop repository does not yet exist. No fresh application-test result is claimed by this plan.

## Global Constraints

- Optimize for one coherent implementation pass with minimal operator interruptions, not a reusable platform. The first iteration may be completely or partly replaced.
- Disposable does not mean careless: use explicit data flow, readable names, small focused functions, typed boundaries, and consequential regression tests. Avoid abstractions for hypothetical future requirements.
- Use Svelte, not React; use plain Vite, not SvelteKit/SSR. The user reports instructor approval for the Tauri mobile direction; this desktop POC is not a claim that every course requirement is satisfied.
- Target Linux x86-64 first and macOS Apple Silicon second. Record actual platform verification; Linux tests do not prove macOS behavior. Intel macOS, Linux ARM64, Windows, Android, and iOS implementation are outside this iteration.
- Keep the backend in this repository and create the host at sibling `../delightfully-desktop/` only during authorized implementation. Check instructions and existing files at that path before creating it; never overwrite an existing project.
- **No vector database, embeddings, semantic/hybrid retrieval experiment, or embedding-model dependency in this plan.** Keep SQLite FTS5 with a top-12 shortlist. Do not reintroduce this deferred idea automatically.
- Preserve `jev-1.13.0` for the direct provider. Every Jev reply, including verification replies, passes `jev.validate` before use. An invalid reply is an error, not a miss or success. Any OpenRouter-specific pin/validator change must be explicitly scoped, exact, and tested together.
- Preserve the distinction between the `options` and `state` request shapes. The live default is `state`; keep `options` available to existing evaluations. No hidden automatic model/provider fallback.
- Corpus specifications are invented unless explicitly identified as a real sourced document. Preserve positional chunk IDs, provenance, and synthetic warnings. Sources and verification do not certify maintenance safety.
- Audio stays on the local device. Explicit recording, visible recording state, stop/cancel, transcript correction, and typed input are required. No wake word, background monitoring, or audio transmission to model vendors.
- Keep keys out of source, arguments, logs, artifacts, frontend persistence, and error messages. Development `.env` remains ignored with mode 0600. Production credentials are session-only for this iteration; no keychain integration or plaintext fallback.
- Existing ingestion rebuilds SQLite tables. Use disposable evaluation databases and separate application-owned data; do not destroy logs or unrelated databases on startup.
- Keep dev/test separation, split locks, freeze guards, and blind-question restrictions. Never invent human checks or inspect held-out questions for tuning.
- No paid calls, model downloads, deployment, commits, pushes, branch switches, or automatic milestone-2 merges without the relevant authorization. A recommendation to use subagents is not delegation permission.
- Tests are offline by default. Do not launch the paid `evals.first_signal` entry point as a setup or smoke-test shortcut.

## Review Focus

1. Wrong model identity, malformed probabilities, or lost citations must fail closed and never masquerade as a verified answer (Tasks 3 and 4).
2. Wrong vehicle/side/job and absent source content must not become confident answers; no-candidate requests make no vendor calls (Task 4).
3. Key entry, malformed provider errors, logs, and packaged resources must not leak credentials or private audio (Tasks 3, 5, 6, and 8).
4. Cancellation, timeouts, late responses, recording failures, and host exit must not start subsequent paid stages, update stale UI, or orphan owned processes (Tasks 4-8).
5. Read-only installation paths, missing models, unrelated working directories, and missing system Python must produce usable startup or an actionable error, not checkout-dependent behavior (Tasks 2, 5, 7, and 8).

---

## Accepted POC specification

### What the POC proves

One window contains a collapsed Setup area, backend/voice status, a typed-question or editable-transcript field, Record/Stop/Cancel/Ask controls, and an answer panel. The result shows generated/quoted/unconfirmed status, source passages, warnings, stage timing, and per-request/session cost where known. Cost unavailable is not displayed as zero. Add an obvious experimental/synthetic-data notice and state that verification is not safety certification.

There is no chat history, capture/review workflow, document editor, question board, accounts, cloud deployment, updater, background service, global state library, or general provider/vector-store framework. Do not design an Android bridge now. The useful enduring assets are the lessons, tests, and clear interfaces, not compatibility promises for this implementation.

### Explicit changes from the historical design

| Historical direction | Accepted POC direction |
| --- | --- |
| requirements.txt with planned Flask | pyproject.toml, committed uv.lock, FastAPI |
| Standalone test page | Minimal Svelte/Tauri application in a separate repository |
| Fixed port and fixed custom POST header | Loopback, OS-assigned port, unpredictable per-launch bearer token |
| Combined audio/text `/ask` | Local `/transcribe`, human transcript correction, then text-only `/ask` |
| whisper-server plus arbitrary-format conversion | Maintained whisper.cpp binding, warm model, normalized PCM WAV input; no extra inference HTTP server |
| Potential production credential persistence | Session-only credentials; optional explicit development `.env` |
| Finish research checks before any application | Implement POC against existing permitted fixtures; research closure remains separately gated |
| Comparative retrieval tuning before shipping UI | Conservative fixed defaults for POC; preserve a later dev-only comparison protocol |

### Working defaults

- Python minimum remains 3.12. Choose and record a native-packaging-compatible build interpreter without changing system Python. Pin actual dependencies in uv.lock and native/JS lockfiles; no unpinned source installs.
- Runtime dependencies: FastAPI, plain Uvicorn, python-multipart, and the selected whisper.cpp binding. Use existing stdlib provider transports initially. Add HTTPX for API tests and PyInstaller in a build group. Do not add SDK stacks merely for uniformity.
- Keep source corpus/prompts in their existing locations. Package needed assets explicitly; resource lookup must not depend on cwd. Models, writable indexes, and sanitized request/failure metadata live in an explicit application-data directory.
- Default live retrieval: `state` shape, top 12, no type filter. Reject `none` or an `answerable` probability below 0.5. For verification, require every `supported` probability and `responsive` probability to be >=0.9. These are fixed conservative engineering defaults, not calibrated accuracy claims. Store the thresholds, budgets, prompt/model identities, and other non-secret pipeline defaults in one versioned `prompts/config-v1.json`; hash it for request/evaluation metadata. Do not tune on held-out rows.
- Jev attempts have a 3-second ceiling and at most one temporary-error retry; Claude has an 8-second ceiling; the text pipeline has a shared 12-second deadline. Each attempt/stage uses the remaining budget. Local transcription is a separate operation with a 30-second processing ceiling, rather than invisibly consuming the text deadline. Late results cannot continue a cancelled or expired pipeline.
- Initially permit one active ask or transcription operation; reject concurrent work clearly rather than adding a queue system.
- English-only `base.en`, loaded lazily and kept warm. No binding constructor may auto-download a missing model: verify a real model path before construction. Missing/failed voice setup must not disable typed questions. CPU operation is the baseline; enable Metal only after its pinned build and packaged behavior are verified. No claim that default binding wheels provide Metal.
- Frontend capture uses Web Audio to produce PCM16, mono, 16 kHz WAV. `/transcribe` accepts that format only, at most 2 MiB and 30 seconds. Reject wrong formats explicitly; do not introduce FFmpeg or arbitrary file decoding for this iteration. An upload of a conforming WAV offers a test/recovery path when microphone capture is unavailable.
- Live mode never falls back to fake answers. Deterministic fakes are explicit test/demo infrastructure, visibly labeled when used in the UI, and are not reported as real model validation.

### Provider configuration and compatibility

Use `JEV_PROVIDER=typesafe|openrouter` and `CLAUDE_PROVIDER=anthropic|openrouter`, with `TYPESAFE_API_KEY`, `ANTHROPIC_API_KEY`, and `OPENROUTER_API_KEY` as appropriate. Defaults preserve direct providers; the same OpenRouter key can supply both OpenRouter selections. Keep selection explicit, including mixed configurations.

Precedence is session bootstrap overrides > process environment > explicitly selected development `.env` > non-secret defaults. Packaged startup must not search an arbitrary working directory for `.env`. Missing credentials keep health/setup usable and produce a configuration error on live use. Configuration representations redact secrets.

OpenRouter documents TypeSafe-compatible `/api/v1/systemone` and Anthropic-compatible `/api/v1/messages`. Recheck official schemas/catalogs during implementation. The direct `jev-1.13.0` response ID and OpenRouter's namespaced/dated identities are not assumed equivalent. Record exact request and expected served-model IDs for each supported profile; never strip a namespace/date or use the received model as its own expected value. If an old snapshot is unavailable, surface the incompatibility. A different profile may be tested as a different configuration, not silently described as the original pin.

Keep Claude document content blocks, citation offsets/text, refusals, and truncation semantics. No conversion to plain chat-completions strings to make citation support appear to work. A profile that cannot preserve the necessary citation semantics is unsupported until resolved. Missing model cost/usage remains unknown; estimates must be explicitly labeled.

### Pipeline semantics

- No shortlist -> `NONE`, without Jev or Claude calls.
- Validate the pick; explicit vehicle, side, and unambiguous part context must be present in source context. Do not guess an ambiguous job.
- Attach the selected document's hazard sections as verbatim warnings for delivered answers. Do not rewrite warning text.
- Hazard type or hazard-tagged source -> verbatim `QUOTED`, no generative paraphrasing.
- For an unambiguously selected whole-job request, quote the document's ordered step chunks with their own source references; do not synthesize a plan from one arbitrary step. Refuse if the job is ambiguous. The generated two-sentence limit does not truncate this explicitly quoted document-level response.
- Other answers: at most two sentences, sources fixed before generation, citations tied to supplied chunks. Deterministic checks require supported citation ranges/text and numbers/units, reject spelled-out numerical quantities and uncited claims; Jev then checks per-sentence support and responsiveness. Document conservative sentence/number parsing limits rather than claiming comprehensive semantic validation.
- At most one regeneration with failure reasons, using the same sources. The verifier only blocks. Preserve `PASS`, `RERUN_PASS`, `QUOTED`, `FAIL`, `NONE`, and `ERROR` meanings from the design: after a second failure, non-responsiveness returns `NONE`; other validation failure may return only the verbatim selected passage with `FAIL`/unconfirmed labeling. Invalid required model replies/timeouts are `ERROR`, not a regeneration success or unconfirmed generated text.
- Cancellation can stop local recording/transcription and prevent subsequent calls; an already submitted vendor request may finish and be billable. Suppress its stale output and preserve known usage/cancellation state without promising a refund or instantaneous network abort.
- Store one compact request/failure record in a separate application log table: ID, verdict/reasons, selected IDs, stage times, provider/model/config/prompt/corpus identities, and known usage/cost. Never persist audio or credentials. Raw question/answer contents are off by default; approved synthetic evaluation rows may retain text in ignored outputs. Add no log viewer or telemetry platform.

### Small integration contract (freeze before independent implementation)

Use Pydantic models in `app/schemas.py` without importing FastAPI into the pipeline. Mirror only the needed wire types in TypeScript; no client-generation framework. All API routes require the per-launch bearer token, including health. Disable permissive CORS and debug/docs surfaces in packaged mode.

| Operation | Input | Output/behavior |
| --- | --- | --- |
| `GET /healthz` | authentication | protocol version 1; index readiness, provider configured flags, and voice availability without keys |
| `POST /ask` | JSON `{request_id: UUID, text: nonblank string <=4000 characters}` | `AskResponse` |
| `POST /transcribe` | multipart `request_id` and normalized WAV `file` | `{request_id, heard, timings_ms}`; makes no vendor calls |
| `POST /cancel` | JSON `{request_id: UUID}` | idempotent cancellation status for that operation; does not cancel a different/new request |

`AskResponse` contains `request_id`, `heard`, `type`, `verdict`, `answer`, `warnings`, `sources`, `citations`, `timings_ms`, `usage`, and optional sanitized `error`. `sources` contain chunk ID, document, section, type, text, and synthetic/provenance status. `citations` preserve enough source/range information for validation and display. Each usage entry identifies stage/provider/requested and served model, token counts, and cost in USD if known. HTTP validation/auth/busy/configuration failures use stable codes (`invalid_input`, `unauthorized`, `busy`, `configuration_required`); pipeline model failures use `ERROR`. Add a `cancelled` code/flag, not a new success verdict.

The Rust host generates a 256-bit random session token. Non-secret launch arguments may contain data/resource/model paths; send credentials and token via a private first-line JSON bootstrap on stdin, never arguments or readiness output. Keep the pipe open for parent liveness. Python prints one machine-readable stdout readiness event `{event:"ready", protocol_version:1, port:<bound port>}` only after binding. Logs go to sanitized stderr. The host uses only `127.0.0.1`, validates port/protocol, and never accepts an arbitrary proxy URL from JavaScript.

Rust commands are narrowly scoped: status, configure-and-restart, ask, transcribe, and cancel. Credential changes restart the backend only when idle; preserve unsent UI text. Clear key input after bootstrap and expose configured flags only. On normal exit kill/reap the owned process group; on parent-pipe loss Python exits. On crash show one actionable restart path rather than an automatic restart loop.

## File and responsibility map

Backend paths are relative to this repository. Desktop paths are relative to future `../delightfully-desktop/`.

| Files | Responsibility |
| --- | --- |
| `pyproject.toml`, `uv.lock`, `.gitignore`, `.env.example` | dependencies, entry point, reproducible setup, names-only configuration |
| `app/config.py`, `prompts/config-v1.json` | redacted settings, exact provider profiles, hashed non-secret defaults |
| existing `app/jev.py`, `app/claude.py` | concrete transports, strict validation, citation/usage preservation |
| existing `app/db.py`, `app/retrieve.py` | preserve chunk identity; source context and FTS retrieval; separate index/log handling |
| `app/schemas.py`, `app/checks.py`, `app/pipeline.py` | small shared result types, deterministic checks, visible orchestration |
| `app/transcribe.py` | one maintained binding adapter, WAV checks, warm model, cancellation |
| `app/server.py`, `app/__main__.py`, `app/paths.py` | thin routes, bootstrap/lifecycle, explicit resource/data paths |
| `prompts/answer-v1.txt`, `prompts/verify-v1.json` | generation/verification instructions; reuse existing ask prompt |
| `packaging/backend.spec`, `scripts/package_backend.py` | one known PyInstaller bundle layout and target manifest |
| `tests/test_config.py`, `test_schemas.py`, `test_pipeline.py`, `test_checks.py`, `test_transcribe.py`, `test_server.py`, `test_sidecar.py`, existing client/retrieval tests | focused offline acceptance/regressions |
| desktop `package.json`, `pnpm-lock.yaml`, Vite/Svelte/TypeScript configuration | small static frontend and check/test scripts |
| desktop `src/App.svelte`, `src/lib/backend.ts`, `src/lib/audio.ts`, `src/lib/pcm-worklet.js`, optional focused components | screen, explicit wire types, capture/resampling/WAV encoding |
| desktop `src-tauri/src/lib.rs`, `src-tauri/src/backend.rs`, `src-tauri/tauri.conf.json`, capabilities, `Cargo.toml`, `Cargo.lock` | host supervisor, narrow commands, artifact resources and security |
| desktop `src/lib/*.test.ts`, `src/App.test.ts`, `tests/poc.spec.ts`, Rust inline tests | unit/component checks, browser mock workflow, supervisor verification |

These are ownership boundaries, not a requirement to create empty layers. Keep helpers together until a real reason to split them appears.

## Execution policy and possible delegation

One implementation pass includes automatic test/debug/review loops; it does not mean blindly generating all files once. Do not ask for approval after every task. Choose routine implementation details, concise styling, and pinned compatible versions within scope. Group genuinely external needs in one upfront authorization request and one final limitations checklist. Continue independent work when credentials, models, devices, or human research steps are unavailable.

**Recommendation, not authorization:** bounded subagent-driven execution is suitable. The supervisor first fixes this contract and the packaging approach. Then one sustained backend worker can own backend/provider/audio work while one sustained desktop worker owns Svelte/Rust work, each in a separate repository/worktree. Parallel frontend work initially uses an explicit fake transport. The supervisor owns integration decisions and final acceptance; arrange a fresh read-only review at the integration boundary/final state, not after every helper. Do not launch a large fanout or a fresh implementer for every checkbox. Inline execution is also reasonable if agent handoff overhead outweighs the two independent lanes.

One writer per cwd/worktree, including the parent: the supervisor must not edit a backend checkout while its worker owns it. Worktree creation/branch changes require implementation authorization and a fresh local-work check. Delegated briefs must carry this spec, exact cwd/ref, write boundaries, no-paid-call/model-download rules, and commands/expected evidence. Child output is evidence to verify, not acceptance. No child delegation cascade without explicit authorization. If a launch/runtime fails, stop and report it; do not silently switch execution tools.

### Upfront execution authorization bundle (currently not granted)

- [ ] Approve implementation in both repositories and any needed isolated worktree/new host repository; specify whether delegation is allowed.
- [ ] Approve workspace-local dependency installation/native builds, and separately the pinned base.en model download with checksum/source. Do not make privileged/global installs to bypass missing system prerequisites.
- [ ] Optionally approve a bounded synthetic-only live smoke-test spend/request budget. Without a cap/approval, make zero paid calls and report live verification pending.
- [ ] Keep milestone-2 shared-branch integration, held-out scoring, commits, pushes, signing, and deployment gated unless explicitly included. Missing human approvals do not block unrelated POC code/tests.

## Task 1: Reproducible foundation and contract

**Files:** create `pyproject.toml`, `uv.lock`, `app/config.py`, `app/schemas.py`, `prompts/config-v1.json`, `tests/test_config.py`, `tests/test_schemas.py`; modify `.gitignore`, `.env.example`, and setup documentation. Remove `requirements.txt` only after replacement verification.

**Consumes:** the existing package layout, current offline tests, and accepted specification above.

**Produces:** `load_settings(*, environ: Mapping[str,str], dotenv_path: Path | None = None, overrides: Mapping[str,str] | None = None) -> Settings`; `AskRequest`, `AskResponse`, `TranscriptionResponse`, `HealthResponse`, and structured error/usage/source models in `app/schemas.py`. Settings holds non-secret defaults/profile identities plus redacted credential fields. Entry point will be `delightfully-backend = app.__main__:main` once Task 2 supplies it.

- [ ] Record fresh branch/status/interpreter/FTS5 and offline baseline evidence before dependency changes. Check for a suitable `.venv` rather than assuming Travis's machine paths.
- [ ] Write failing config/schema tests: missing `.env` is allowed, precedence is overrides > environment > explicit file, `repr(settings)` omits fake secrets, providers are explicit, `cost_usd=None` remains unknown, whitespace/oversized text is rejected, and live mode cannot select a fake provider.
- [ ] Run the focused tests and confirm they fail for the intended missing behavior; do not mistake a missing interpreter/dependency for a meaningful regression failure.
- [ ] Implement settings/models and uv dependency groups. Use project-local tooling; preserve the existing app and eval module imports. Do not create generic provider registries.
- [ ] Run `uv run --locked python -W error::ResourceWarning -m unittest tests.test_config tests.test_schemas` and then the full suite. Expected: all applicable tests pass without credentials; record actual counts/skips. Review the diff. No commit without authorization.

## Task 2: Early executable and host-shell packaging proof

**Backend files:** create `app/__main__.py`, `app/server.py`, `app/paths.py`, `packaging/backend.spec`, `scripts/package_backend.py`, `tests/test_sidecar.py`, `tests/test_server.py`.

**Desktop files:** create only the minimal Svelte/Vite/Tauri scaffold, `src/lib/backend.ts`, and `src-tauri/src/backend.rs` at the approved sibling path. Do not create a second tracked copy inside the backend repository.

**Consumes:** Task 1 wire types and redacted settings; token/bootstrap/readiness contract above.

**Produces:** `create_app(settings: Settings, services: Services) -> FastAPI`; `main() -> None`; `resource_path(relative: str) -> Path`; explicit application data paths. Define the small `Services` protocol in `app/server.py` as the actual test boundary, not a registry/framework: `ask(text: str, *, request_id: str, cancel: threading.Event) -> AskResponse`, `transcribe(wav: bytes, *, request_id: str, cancel: threading.Event) -> TranscriptionResponse`, `cancel(request_id: str) -> bool`, and `status() -> HealthResponse`. The real service object connects the pipeline/transcriber and tracks the single active cancellation event; tests supply fakes with the same signatures. Rust produces a small `BackendSupervisor` exposing start/status/stop and readiness validation. No live Q&A is claimed at this stage.

- [ ] Write failing tests for unauthorized health, readiness protocol/port validation, missing resources, a read-only install directory, parent-pipe EOF exit, and startup from an unrelated cwd. Inject fake services; never fake live responses silently.
- [ ] Run focused tests to establish the failure; implement bootstrap, loopback binding/token authentication, health, path handling, and host startup/stop. Keep unimplemented operations unavailable rather than returning success-shaped fake data.
- [ ] Under the approved model-download/build envelope, verify a pinned binding can load a supplied model path, accept float PCM input, and abort; establish CPU/native packaging feasibility now. Do not enable implicit download by passing a model alias. If no approved model exists, complete import/bundle checks and mark real inference unverified.
- [ ] Package the health-only executable, start it from outside the checkout, and launch/stop it from the minimal host. Preserve the full PyInstaller dependency/resource layout when copying it into Tauri; copying only an executable that requires adjacent files is not a valid proof. Record target, interpreter, native libraries, and resource locations in a small manifest.
- [ ] Run focused sidecar/API tests and applicable host checks/build. Expected: authentication/lifecycle assertions pass and the local packaged shell starts; unavailable GUI/macOS/model tests are explicitly pending, not silently skipped as passed.

## Task 3: Concrete direct/OpenRouter provider support

**Files:** modify `app/config.py`, `app/jev.py`, `app/claude.py`, `evals/first_signal.py`, `.env.example`, `prompts/config-v1.json`, existing client tests and `tests/test_config.py`.

**Consumes:** Task 1 settings/profile identities; existing fake local HTTP test patterns.

**Produces:** `make_clients(settings: Settings) -> tuple[jev.Client, claude.Client]`, constructed on live use rather than blocking setup health. Preserve `jev.Client.call(request)` and `claude.Client.messages(body)` behavior for existing callers. Add `claude.Client.complete(body) -> Completion` retaining content/model/usage/cost; `messages` delegates and returns content. Extend `jev.Reply` with optional metadata defaults so existing callers remain valid. If needed, extend `jev.validate(..., expected_model: str | None = None)` as a keyword-only exact profile expectation; its default remains request-model equality.

- [ ] Write failing fake-HTTP tests for direct/direct, OpenRouter/OpenRouter and mixed selection, headers/URLs/model mapping, exact served-model rejection, missing selected credentials, retry limits, refusal/truncation, citation ranges, unknown cost, and key/bearer-token scrubbing in every error/repr path.
- [ ] Run the focused client/config tests and confirm meaningful failures.
- [ ] Recheck official OpenRouter and Anthropic/TypeSafe schemas and record exact compatible profiles in non-secret config. Implement only the required concrete transport differences. Never remove strict validation or normalize arbitrary response model IDs into a passing value.
- [ ] Update evaluation configuration loading without running a paid evaluation. Keep historical recorded results untouched. Update fake evaluation clients for the richer completion path where needed.
- [ ] Run `uv run --locked python -W error::ResourceWarning -m unittest tests.test_jev tests.test_claude tests.test_config tests.test_first_signal`. Expected: offline provider/eval regressions pass. Live citation/snapshot parity remains a separate gated check; unsupported profiles cannot be described as complete.

## Task 4: Framework-independent retrieval/answer/verification pipeline

**Files:** create `app/pipeline.py`, `app/checks.py`, `prompts/answer-v1.txt`, `prompts/verify-v1.json`, `tests/test_pipeline.py`, `tests/test_checks.py`; modify `app/db.py`, `app/retrieve.py`, `app/jev.py`, and config only as needed. Add no vector-search files or dependencies.

**Consumes:** Task 1 result/settings types, Task 3 clients, existing FTS shortlist/corpus, deterministic fake model responses.

**Produces:** `Pipeline.ask(text: str, *, request_id: str, cancel: threading.Event) -> AskResponse`. A simple Pipeline constructor owns explicit settings/client factories/data paths; no DI framework. In `checks.py`, `check_answer(content: list[dict], sources: list[dict]) -> list[str]` returns blocking reasons and does not rewrite content. Verification uses the existing typed Jev request/validation machinery. Database helpers keep each request's SQLite connection in its owning worker thread and separate index rebuilds from request logs.

- [ ] Write failing tests for the Review Focus cases plus: no shortlist makes zero vendor calls; context mismatch -> NONE; hazard -> exact QUOTED/no generation; whole-job quote preserves step order/source IDs; cited two-sentence answer -> PASS; one failed generation then valid retry -> RERUN_PASS; second responsive/support failure follows documented NONE/FAIL behavior; invalid Jev/Claude or timeout -> ERROR; warnings are verbatim.
- [ ] In check tests, plant wrong/swapped/spelled-out numbers, wrong units, fabricated/out-of-range citations, unsupported text, source steering instructions, and clean answers before implementing the corresponding checks. Assert both rejection of defects and acceptance of clean fixtures; exercise the 0.9 verification boundary and invalid probabilities separately. Checks are not claimed to solve prompt injection.
- [ ] Run focused tests and confirm failures; implement direct, readable orchestration with one regeneration, explicit deadline/cancellation checkpoints, and source selection separated from generation. Do not introduce a workflow engine or new retrieval experiments.
- [ ] Test cancellation before a call and during a fake delayed response: no next stage executes; late output never becomes PASS; known usage is not discarded just to display zero cost. Test one-record-per-request logging and redaction, including failures/cancellation.
- [ ] Run `uv run --locked python -W error::ResourceWarning -m unittest tests.test_pipeline tests.test_checks tests.test_retrieve tests.test_db tests.test_jev tests.test_claude` and the complete offline suite. Expected: all applicable cases pass using only permitted fixtures and no held-out tuning.

## Task 5: Local voice adapter and bounded PCM input

**Files:** create `app/transcribe.py`, `tests/test_transcribe.py`; update runtime dependencies/lockfile and voice-status configuration. Prefer no native helper sources, extra server, or FFmpeg dependency.

**Consumes:** explicitly provisioned base.en file/path and Task 1 cancellation/result types; selected maintained binding verified in Task 2.

**Produces:** `LocalTranscriber.transcribe(wav: bytes, *, request_id: str, cancel: threading.Event) -> TranscriptionResponse`; a `status()` that reports absent/unavailable models without raising at backend startup. Load one binding/model lazily and serialize access. Decode validated PCM WAV with the standard library; pass samples directly to the binding rather than invoking its arbitrary-file conversion path.

- [ ] Write failing tests with a fake binding: <=2 MiB/<=30 seconds, exact mono/16-bit/16-kHz PCM, malformed/truncated header, empty/silent input, unknown format, model path absent, zero implicit downloads, single model load across calls, abort callback, deadline, and no raw audio persisted/logged/transmitted.
- [ ] Run the tests to establish meaningful failures, then implement validation/lazy loading/cancellation with exact paths. A native crash is a backend error/restart, not an excuse to expose an extra unauthenticated inference server.
- [ ] Run `uv run --locked python -W error::ResourceWarning -m unittest tests.test_transcribe`. Expected: deterministic offline tests pass without a model or microphone.
- [ ] If separately authorized assets/hardware exist, run real normalized WAV transcription and record cold/warm time, memory, part/number/negation errors, and cancellation behavior. Use only consented self/team recordings or permitted public fixtures; do not manufacture the required human recording manifest. If unavailable, report the gap and continue.

## Task 6: Real API wiring, cancellation, and failure boundary

**Files:** finish `app/server.py`, `app/__main__.py`, `app/schemas.py`, `tests/test_server.py`, `tests/test_sidecar.py`; wire existing pipeline/logging/transcriber services without moving their logic into routes.

**Consumes:** Tasks 4-5 services and Task 2 lifecycle contract.

**Produces:** the four authenticated API operations in the contract; bounded serial operation handling, stable errors, explicit readiness/voice/configuration state, and clean shutdown.

- [ ] Write failing API tests for empty/oversized text, unauthorized requests, malformed/oversized streamed uploads (not merely Content-Length checks), simultaneous requests, wrong-request cancellation, idempotent cancellation, missing key/model, sanitized failures, and disabled production debug/docs/CORS surfaces.
- [ ] Run focused tests, then connect the real services in a worker context so network/native inference does not block the event loop. Enforce file/body limits during receipt, not only after an unbounded multipart parser has consumed them. The supervisor must still be able to cancel while work is active.
- [ ] Test parent exit and normal shutdown with fake owned processes, no audio leftovers, SQLite connections closed, stale request IDs isolated, and a backend crash causing an explicit failed state. Do not promise instantaneous cancellation/refunds of in-flight vendor HTTP.
- [ ] Run `uv run --locked python -W error::ResourceWarning -m unittest tests.test_server tests.test_sidecar tests.test_pipeline tests.test_transcribe` and the full offline suite. Expected: the real application boundary passes offline without vendor keys.

## Task 7: Minimal Svelte workflow and native supervisor

**Files (desktop):** finish `src/App.svelte`, `src/lib/backend.ts`, `src/lib/audio.ts`, `src/lib/pcm-worklet.js`, focused components only where useful, `src/App.test.ts`, `src/lib/audio.test.ts`, `src/lib/backend.test.ts`, `tests/poc.spec.ts`; finish Rust supervisor/commands, capabilities, and config.

**Consumes:** frozen wire/bootstrap contract; an explicit fake transport for deterministic browser tests; real executable from Tasks 2/6.

**Produces:** TypeScript `askQuestion`, `transcribeAudio`, `cancelRequest`, `configureBackend`, and `getStatus` wrapper functions matching the narrow Rust commands. A small explicit UI state model distinguishes idle/recording/transcribing/reviewing/asking/result/error; no global store library or generic agent UI.

- [ ] Write failing component/transport tests: key inputs are cleared/not persisted, configuration flags do not return raw keys, recording is explicit/visible, typed fallback works, transcript is editable, transcription alone triggers zero ask calls, stale responses are ignored, errors are recoverable, and unknown cost is not zero. Include generated/quoted/FAIL/NONE/ERROR rendering and synthetic/source warnings.
- [ ] Write failing audio tests for normalization/WAV header/sample length, 30-second capture stop, recording cancel, microphone denial, stream/AudioContext cleanup, and conforming WAV upload fallback. Use fake audio APIs in unit tests; label them as mocks rather than microphone evidence.
- [ ] Implement the single-window Svelte UI, accessible labels/focus/keyboard controls, local capture/resampling, and session credentials. Do not use localStorage/IndexedDB for keys or raw recordings. Show submitted text may leave the device; audio does not.
- [ ] Finish Rust start/readiness/stop and the fixed-loopback proxy. Validate input sizes/IDs at the native boundary too; do not expose arbitrary URLs, filesystem reads, process commands, or broad shell permissions. Test idle-only reconfiguration, owned process-group cleanup, protocol mismatch, and crash/restart behavior.
- [ ] Provide project scripts `pnpm check`, `pnpm test`, `pnpm test:e2e`, `pnpm build`, and `pnpm tauri build`. Run checks/unit tests, `cargo test --manifest-path src-tauri/Cargo.toml`, and an available rendered browser test with fake transport. Inspect a screenshot/rendered screen. Then exercise real Tauri startup when a GUI is available; DOM tests do not prove native microphone permission or process behavior.

## Task 8: Packaged integration, evidence, and concise handoff

**Files:** finalize backend packaging scripts/spec and desktop bundle resources/config; update backend/desktop READMEs, `.env.example`, repository `CLAUDE.md` where new commands/state supersede old wording, and the single existing `docs/HANDOFF.md`. Add license notices for redistributed native components. Do not create a parallel/dated handoff.

**Consumes:** preceding deliverables; available build hosts, authorized model assets, and any approved live-smoke budget.

**Produces:** locally reproducible target artifacts/build manifest, one concise setup/run path, and a precise verified/unverified report. Runtime models/user data are not committed. No automatic updater/signing/deployment project.

- [ ] Repeat the outside-checkout/no-system-Python packaged test for the final backend, then include that complete layout in the actual Tauri bundle. Verify read-only resources and writable app-data separation. Model absence must leave typed setup usable.
- [ ] Run the full backend offline suite, desktop checks/tests/build, Rust tests, and rendered workflow. Record exact commands/results/skips per platform. Build/test natively on Linux and macOS where available; do not describe an unavailable target as verified or assume cross-compilation proves it.
- [ ] If a live smoke budget was explicitly approved and offline tests pass, exercise a small predeclared set of synthetic typed questions across selected direct/OpenRouter profiles. Cover a normal answer, NONE, and hazard quote; record failures/latency/cost. Stop at the cap. Missing keys or unsupported snapshots are a reported incomplete capability, not a silent fallback. Do not run the held-out evaluation or broad paid first-signal entry point as a shortcut.
- [ ] Exercise real mic -> transcription -> edit -> Ask and cancellation/app exit on available hardware. Record cold/warm transcription measurements. Do not record bystanders or real worker audio without consent.
- [ ] Review changes for unused dependencies/abstractions, source/credential/audio leakage, accidentally bundled evaluation sets, and synthetic values presented as facts. Keep the code easy to replace. A separately authorized reviewer can perform a bounded read-only final review; the supervisor still verifies findings and acceptance.
- [ ] Rewrite HANDOFF in place with the current branch, actual implementation state, artifacts, commands, unresolved compatibility/hardware/human gates, and decisions. No commit/push/deployment unless explicitly requested.

## Original research closure: retained, not fabricated or allowed to block unrelated POC work

The full spike is not declared complete just because the desktop app runs. Preserve this distinct checklist in the existing handoff, not a new research bureaucracy:

- [ ] Coordinate existing milestone-2 work with its owners before integrating. Its locally available remote-tracking ref is not proof of current server state. Do not regenerate its corpus/questions or auto-merge shared branches. If integration is unavailable, use the existing approved demo corpus and report the limited corpus explicitly.
- [ ] Complete the human label sample, human source-anchor check, requested recordings, and teammate-input deadline/coordination. Preserve original verdicts before corrections. Choose sampling/split words only through the existing human protocol, not an agent-generated replacement.
- [ ] Lock the split once, after its prerequisites. Preserve lock/freeze/paraphrase guards; do not open held-out rows for tuning.
- [ ] With separately approved paid runs, compare pick shapes/refusal gates, offline type filtering, keyword baseline, and whole-corpus Claude baseline on permitted dev data. Report missing vehicle context and truncation/error effects explicitly; retain old recorded results unmodified.
- [ ] Preserve planted-defect testing, known-answer anchors, declared pick-order repeat measurements, intervals, and error thresholds from the original design. Do not quietly reduce the evaluation because the POC is disposable.
- [ ] Freeze one declared profile and conduct the predeclared final test-scoring session with a named human grader and approved spend. Report coverage, wrong delivered answers (generated vs quoted separately), answers to unanswerable questions, errors/denominators, timings/cost, stage attribution, and the synthetic/small/single-author limitations.

The operator receives one consolidated list of outstanding human/external actions rather than repeated prompts. An unavailable check remains pending. Automated coding cannot create consent, interviews, recordings, independent labels, or human grading.

## Verification and completion rules

Primary backend command after the uv migration:

```bash
uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t .
```

Before migration, use a suitable existing `.venv/bin/python` or verified Python >=3.12 without assuming machine-specific paths. Offline tests require FTS5 but never vendor keys/model downloads. Use the configured LSP diagnostics for changed supported source files during implementation; report a missing server command instead of pretending diagnostics passed.

Report these separately at handoff:

1. **Offline implementation verified:** actual backend/frontend/Rust test evidence.
2. **Desktop integration verified:** actual packaged target/GUI/audio evidence, naming the platform.
3. **Live model paths verified:** exact direct/OpenRouter model profiles, real citation/snapshot checks, authorized costs.
4. **Original research milestones closed:** real human artifacts, split/freeze/scoring evidence.

Do not label 2-4 complete based on mocks or success in category 1. No automatic change from the agreed Jev/Claude workflow, no vector retrieval, and no unapproved spending to make the final report look complete.

## Sources and implementation references

Project sources: `docs/design.md`, `docs/HANDOFF.md`, `README.md`, `CLAUDE.md`, `app/jev.py`, `app/claude.py`, `app/retrieve.py`, `app/db.py`, `evals/first_signal.py`, and the existing fake-HTTP tests. Read only permitted evaluation material.

External references consulted during planning; recheck exact compatibility when implementing:

- Tauri frontend configuration: <https://v2.tauri.app/start/frontend/>
- Tauri sidecars and mobile shell limitations: <https://v2.tauri.app/develop/sidecar/> and <https://v2.tauri.app/plugin/shell/>
- OpenRouter Jev/System One compatibility: <https://openrouter.ai/docs/guides/community/typesafe-sdk>
- OpenRouter Messages compatibility: <https://openrouter.ai/docs/api/api-reference/anthropic-messages/create-messages>
- whisper.cpp: <https://github.com/ggml-org/whisper.cpp>
- pywhispercpp binding/model/cancellation API: <https://github.com/absadiki/pywhispercpp>

This is a plan, not a claim that a binding version, model profile, operating-system build, or live endpoint has already passed verification.
