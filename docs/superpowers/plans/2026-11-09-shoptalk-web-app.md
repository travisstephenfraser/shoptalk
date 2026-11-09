# ShopTalk Web App Implementation Plan (revision 3)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A phone-first ShopTalk web app, served by the existing FastAPI backend, with voice and text ask, every answer state, a role-play question board that points to threads but never feeds Ask, and docs browsing, matching the approved Workbench mockups.

**Architecture:** Patrick's `uv-fastapi` backend gains protocol 2 (context in, context and provenance out), a severity question in the one Jev pick request, vehicle-scoped retrieval, rebuilt context gates measured against his frozen gates, a SQLite board store, and a web launch mode that serves a Svelte build from `web/dist` on `127.0.0.1:5057` behind a raw-Host check and a launch token. The front end is Svelte 5 + Vite + TypeScript, styled from the ShopTalk design-system tokens.

**Tech Stack:** Python 3.13 (uv, `uv.lock`), FastAPI 0.162, Starlette 0.52.1, SQLite FTS5, pywhispercpp 1.5.1; Node 26, pnpm 12.15.0, Svelte 5.57.3, Vite 8.3.5, `@sveltejs/vite-plugin-svelte` 7.3.1, TypeScript 5.9.3, svelte-check 4.7.7, Vitest 5.0.5, @testing-library/svelte 5.4.2, jsdom 30.1.3, `@playwright/test` 1.64.1 (run against the installed Chrome via `channel: "chrome"`, no browser download).

**Spec:** `docs/superpowers/specs/2026-11-09-shoptalk-web-app-design.md`, including the four scope decisions of 2026-11-09 (role-play lead, board pointer only, Docs-only notes, scripted synthetic data). Mockups: https://shoptalk-mockups.vercel.app (`workbench.html`, `board.html`). Design system: https://claude.ai/artifact/3s2V5ALvMspxjHouaqtmgr (`tokens.json`, `README.md`, `components/bundle.css`).

**Revision 3** answers an independent review that returned DO NOT BUILD on revision 2. The board-serving gate, promotion into Ask, the severity evidence run and the split-exposure machinery are out of scope (see "Deferred" at the end).

## Global Constraints

- Every value in `corpus/` is invented; the synthetic banner shows with every synthetic value: answers, warnings, history rows, search snippets, passage and document views.
- The five milestone-1 corpus files are byte-frozen (`tests/test_corpus.py`); no task edits any corpus file.
- Tests come first. Python suite: `uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t .`. Front end: `pnpm --dir web test`. Both pass before any paid run. Offline tests make no network calls.
- Every Jev reply goes through `jev.validate`; a failed reply is an ERROR. Jev stays pinned to `jev-1.13.0`.
- Chunk ids stay positional (`<file stem>#<n>`).
- **Board text never reaches Ask.** No response field carries board answer text. Board notes never enter retrieval, `corpus/` or any eval run.
- **Pilot data is synthetic.** Fictional roster, scripted questions taken from `evals/first_signal.jsonl`, scripted board replies. Model payloads never carry roster ids, names, tokens or keys.
- **Protect the unlocked split.** Implementers do not open `evals/pool.jsonl`, do not run `evals.m2_check`, and run the builder-visible suite, which skips the pool-reading structure tests (Task 1). Travis runs those as custodian and reports pass/fail only.
- `evals/exempt.txt` is never edited; the gate vocabulary lives in `prompts/gates-v1.txt`.
- Keys live only in `.env` (0600). The page never sees a key. Audio goes only to local Whisper.
- Bind `127.0.0.1` only. No CORS. No hosting.
- Paid calls need Travis's go-ahead in the session.
- `docs/HANDOFF.md` is rewritten whole when state changes.
- Design rules: no coloured edge accent on one side of a card, answer counts as an italic `*N answers` footer, equal-size paired buttons, yellow = definitive, orange = not definitive, red = outage only.
- No push without Travis; `git fetch` and a behind-check as their own step before any push.

## Review Focus

1. **A question naming no vehicle or side where documents disagree** ("front caliper bracket bolt torque", "what's the torque on the lug nuts"): a chooser, never one document's number. Tasks 4 and 6.
2. **Silence or noise** (Whisper's 422 no-speech, blank text): the too-loud prompt and zero ask calls. Tasks 9 and 11.
3. **A late response after the worker changed vehicle:** the answer shows the context it was asked in, never the new chip's. Task 11.
4. **Any path that would put board answer text into an Ask response:** none exists; a schema invariant and a route test pin it. Tasks 3 and 8.
5. **A hostile or rebound Host:** rejected before any HTML (with the token) or body is read. Task 9.

---

### Task 1: Merge milestone 2, macOS environment, custodian-only pool tests

**Files:**
- Modify: `CLAUDE.md`, `README.md`, `docs/HANDOFF.md` (conflicts), `.gitignore`, `tests/test_sets.py` (skip guard)
- Possibly create: `tests/fixtures/corpus-m1/*.md`

**Interfaces:**
- Produces: branch `web-app` with the 16-document corpus and milestone-2 tooling; builder-visible suite green; `SHOPTALK_CUSTODIAN=1` runs the pool-reading structure tests.

- [ ] **Step 1:** `brew install uv pnpm`; `uv sync --locked --python 3.13 --group test`. Expected: `git diff --quiet uv.lock`.
- [ ] **Step 2:** Verify `git rev-parse milestone-2` (or `origin/milestone-2` in a clone) is `0da966def8e9ec3aa174f92741919369ad6deeb8`; merge that ref. Expected conflicts: exactly `CLAUDE.md`, `README.md`, `docs/HANDOFF.md`.
- [ ] **Step 3:** Resolve. `CLAUDE.md`: macOS commands, both rule lists, milestone-2 state, Patrick's session-only instructions removed, plus the "Protect the unlocked split" rule above. `README.md`: Patrick's introduction plus one paragraph on this build. `docs/HANDOFF.md`: milestone-2's, rewritten in Task 14.
- [ ] **Step 4:** `.gitignore` adds `.superpowers/`, `web/node_modules/`, `web/dist/`, `web/test-results/`.
- [ ] **Step 5:** In `tests/test_sets.py`, wrap the class with `@unittest.skipUnless(os.environ.get("SHOPTALK_CUSTODIAN") == "1", "pool-reading structure checks run by the split custodian only")`. Do not run it yourself.
- [ ] **Step 6:** Run the builder-visible suite. If a pipeline or services test fails only because it reads the real corpus, copy the five milestone-1 files from `a905e30` into `tests/fixtures/corpus-m1/` and pass `corpus_dir=` in that test.
- [ ] **Step 7:** Expected: `OK` with the custodian skip and the unlocked-split skip, each named in the output. Record both in the commit message.
- [ ] **Step 8:** Commit. Ask Travis to run `SHOPTALK_CUSTODIAN=1 <suite>` and report pass/fail.

### Task 2: System metadata as a versioned sidecar

**Files:**
- Create: `prompts/systems-v1.json`
- Modify: `app/db.py`
- Test: `tests/test_db.py`

**Interfaces:**
- Produces:
  - `prompts/systems-v1.json`: `{"version": "systems-v1", "systems": ["Brakes", "Fluids & filters", "Electrical", "Shop safety"], "documents": {"<stem>": "<system>", ...}}` with: Brakes = `front-brake-pads`, `front-brake-pads-larch`, `rear-brake-pads`, `rear-brake-shoes`, `brake-fluid-flush`; Fluids & filters = `oil-change`, `oil-change-larch`, `coolant-drain-refill`, `transmission-fluid-service`, `engine-air-filter`; Electrical = `battery-replacement`, `alternator-replacement`; Shop safety = `lift-operation`, `shop-safety`, `shop-waste`, `osha-brake-clutch-asbestos`.
  - `db.ingest(corpus_dir, db_path, *, systems: dict[str, str] | None = None)`: when given, every document must have a known system (else `ValueError`); stored in a new `system` column (empty string when no map). Explicit INSERT column list and every SELECT projection updated. `INDEX_VERSION = "parser-1/schema-2"`; the index identity includes the map's sha256.
  - `db.list_documents(conn, *, vehicle: str | None = None, system: str | None = None) -> list[dict]` → `{"doc","title","vehicle","system","synthetic","steps","hazards","notes"}`, sorted by system then title; `vehicle` matches the document's vehicle or `"all vehicles"`.
- [ ] **Step 1: Failing tests:** `test_systems_map_covers_corpus`; `test_unknown_system_rejected`; `test_ingest_without_map_still_works` (temp fixture corpus); `test_list_documents_tarn_brakes` (docs `brake-fluid-flush`, `front-brake-pads`, `rear-brake-pads`; steps `4, 6, 6`; hazards `2, 2, 1`); `test_list_documents_includes_shop_wide` (Larch + Shop safety → 4); `test_corpus_bytes_and_ids_unchanged`.
- [ ] **Step 2:** Run; expect failures. **Step 3:** Implement. **Step 4:** Suite OK. **Step 5:** Commit.

### Task 3: Protocol 2 wire types

**Files:**
- Modify: `app/schemas.py`, `app/__main__.py`, `app/server.py` (diagnostic strings), `tests/test_schemas.py`, `tests/test_sidecar.py`, `tests/test_server.py`

**Interfaces:**
- Produces (`WireModel`, `extra="forbid"`):
  - `PROTOCOL_VERSION = 2`; strict integer check kept.
  - `Severity = Literal["high","medium","low"]`.
  - `AskRequest`: `+ vehicle: str | None = None`, `+ job: str | None = None`.
  - `Source`: `+ vehicle: str`, `+ system: str`, `+ section_body: str` (the section text without the prefixed title and heading), `+ citation_offset: int` (where `section_body` starts inside `text`, so the client maps `Citation` offsets).
  - `Candidate`: `doc, title, vehicle, section, chunk_id: str`.
  - `BoardPointer`: `post_id: int, question: str, severity: Severity, status: Literal["open","answered","approved"], identical: bool`. **No answer field.**
  - `StageCost`: `stage: str, cost_usd: float | None` (None = unknown, distinct from 0).
  - `DebugInfo`: `probabilities: dict[str, dict[str, float]]` (Jev question → option → probability), `shortlist_size: int, pick: str | None, reasons: list[str], timings_ms: dict[str, float], costs: list[StageCost], total_cost_usd: float | None` (None when any attempted stage's cost is unknown), `prompt_hash, config_hash, corpus_hash: str`.
  - `AskResponse`: `+ severity: Severity | None = None`, `+ vehicle: str | None = None`, `+ job: str | None = None` (the context the request ran with, echoed), `+ candidates: list[Candidate] = []`, `+ board: BoardPointer | None = None`, `+ debug: DebugInfo | None = None`.
- [ ] **Step 1: Failing tests:** `test_ready_event_v2` (`ReadyEvent(port=12345).protocol_version == 2`); `test_bootstrap_v2_valid_token_accepted`; `test_bootstrap_rejects_old_and_malformed_versions` (1, 2.0, true, "2", each with a valid token); `test_ask_fields_and_defaults`; `test_board_pointer_has_no_answer_field` (`"answer" not in BoardPointer.model_fields` and constructing with `answer=` raises); `test_debug_total_cost_unknown_when_any_stage_unknown`.
- [ ] **Step 2:** Run; expect failures.
- [ ] **Step 3:** Implement; move positive fixtures in sidecar/server tests to 2, keep 1 in rejection cases; update the v1 strings in `app/__main__.py` and `app/server.py`. Root routes and token-only sidecar auth unchanged.
- [ ] **Step 4:** Suite OK. **Step 5:** Commit.

### Task 4: Context gates rebuilt and measured case by case against Patrick's

**Files:**
- Create: `app/gates.py`, `prompts/gates-v1.txt`, `tests/fixtures/gates_baseline.py` (frozen copy of Patrick's `PARTS`, `SIDES`, `_context`, `_unambiguous`, `_whole_job_matches` as functions), `evals/confusers.py`, `docs/results/gate-flips.md`
- Modify: `app/pipeline.py`, `app/retrieve.py`
- Test: `tests/test_gates.py`, `tests/test_retrieve.py`, `tests/test_pipeline.py`

**Interfaces:**
- Produces:
  - `prompts/gates-v1.txt`: vocabulary copied once from `evals/exempt.txt`, plus `left`, `right` and corpus plurals; included in `Pipeline.prompt_hash`.
  - `retrieve.shortlist(conn, question, k=12, *, vehicle=None)`: vehicle filter `c.vehicle = ? or c.vehicle = 'all vehicles'`.
  - `gates.words(text) -> set[str]` (`retrieve.terms` plus plural folding).
  - `gates.GateResult` (dataclass): `ok: bool, reason: Literal["ok","context_mismatch","ambiguous_job"], candidates: list[dict]`.
  - `gates.check(text, chunk, chunks, vocab, *, vehicle=None) -> GateResult`: Patrick's context rule over `words()` (a set vehicle counts as named); then ambiguity: another non-hazard document competes when it passes context, contains the question's part words **and** contains evidence for the asked operation or quantity (a number with a unit when the question asks how much, how tight, how long, how far, how many or what torque); competition by vehicle **or** side, as Patrick's gate has it. `all vehicles` documents never become a vehicle choice. Patrick's whole-job title binding and the context and ambiguity checks before a procedural QUOTED stay in force.
  - Candidate representative chunk: the competing document's chunk with the same section heading, else the one with the most part-word overlap that carries the quantity evidence.
  - `evals/confusers.py::generate(chunks) -> list[dict]`: for every quantity appearing in two or more documents with different values, one question naming the part and quantity with no side or vehicle. Dev-only, from `corpus/`.
- [ ] **Step 1: Failing tests** (real 16-document index in a temp dir):
  - `test_vocabulary_versioned` (file exists; `evals/exempt.txt` sha256 equals its `0da966d` value, hard-coded).
  - `test_plural_folding`.
  - `test_same_job_two_vehicles` (pick `front-brake-pads#6`, "front caliper bracket bolt torque" → reason `ambiguous_job`, candidate docs `front-brake-pads`, `front-brake-pads-larch`).
  - `test_side_ambiguity_kept` (pick `front-brake-pads#6`, "caliper bracket bolt torque on the tarn sedan" → candidates include `rear-brake-pads`).
  - `test_lug_nuts_no_vehicle` (pick `rear-brake-shoes#7`, "what's the torque on the lug nuts" → `ambiguous_job`).
  - `test_chip_resolves_vehicle` (as `test_same_job_two_vehicles` with `vehicle="Tarn sedan"` → ok).
  - `test_conflicting_chip_and_spoken_vehicle` ("larch pickup front caliper bracket bolt torque" with chip `Tarn sedan` → `context_mismatch`).
  - `test_no_quantity_no_candidate` ("what's the coolant capacity" with pick in `coolant-drain-refill`: `shop-waste` mentions coolant without a capacity and is not a candidate).
  - `test_front_question_rejects_rear_pick` (`rear-brake-pads#6` → `context_mismatch`).
  - `test_fixture_ids_hold_their_values` (`front-brake-pads#6`→79 ft-lb, `front-brake-pads-larch#6`→129 ft-lb, `rear-brake-pads#7`→76 ft-lb, `rear-brake-shoes#7`→98 ft-lb).
  - `test_replay_per_case`: for each first_signal row and each confuser, run baseline and new gates with the gold pick **and** every plausible wrong pick (each shortlist chunk in a twin document, with and without a vehicle). Record shortlist membership, disposition, reason and candidate docs per case. Fail on any baseline-NONE→new-answer flip not listed in `docs/results/gate-flips.md` "Approved" (keyed by question, vehicle, pick id, old and new disposition), on any unexplained answer→NONE change for a gold pick, and on any wrong-twin pick the new gate accepts where the baseline refused.
  - In `tests/test_pipeline.py`, split `test_ambiguous_detail_without_side_and_wrong_part_refuse` into a no-side case asserting `ambiguous_job` and a wrong-part case asserting `context_mismatch` (through the gate result now, through `DebugInfo.reasons` after Task 6).
  - `tests/test_retrieve.py::test_vehicle_filter`.
- [ ] **Step 2:** Run; expect failures.
- [ ] **Step 3:** Implement; the pipeline calls `gates.check`.
- [ ] **Step 4:** Write every proposed flip into `docs/results/gate-flips.md` "Proposed". **Stop: Travis and Patrick approve or reject each.** Rejected flips are fixed in the gate.
- [ ] **Step 5:** Suite OK. **Step 6:** Commit, naming the change to Patrick's safety logic.

### Task 5: Severity in the Jev request (ask-v2, config-v2)

**Files:**
- Create: `prompts/ask-v2.json`, `prompts/config-v2.json`, `app/prompts.py`
- Modify: `app/jev.py`, `app/pipeline.py`, `app/config.py`, `tests/test_pipeline.py` and `tests/test_pipeline_native_citations.py` (fakes)
- Test: `tests/test_jev.py`, `tests/test_pipeline.py`

**Interfaces:**
- Produces:
  - `prompts/ask-v2.json`: ask-v1 plus `"version": "ask-v2"` and `"severity": {"instructions": "If the worker acted on a wrong answer to this question, how bad would it be? Judge the question itself.", "criteria": {"high": "A torque, measurement, capacity, specification, or anything about safety, protective gear or a hazard.", "medium": "The order of steps, which tool or part, or how to do a step.", "low": "Where something is kept, shop routine, or anything that cannot hurt a person or a vehicle."}}`.
  - `prompts/config-v2.json`: config-v1 plus `"version": 2` and `"prompts": {"pick": "ask-v2.json"}`. `app/prompts.py::load_pick(settings) -> tuple[dict, str]` is the one loader (prompt and its hash); config-v1 and `evals/first_signal.py`'s ask-v1 use stay for historical reproduction.
  - `jev.severity_question(prompt, question, *, salt="", order: list[str] | None = None) -> dict` (one builder; `order` overrides the shuffle for tests and evidence runs). `build_ask` adds it when `"severity" in prompt`: state shape → `type, passage, answerable, severity`; options shape → `type, passage, severity`. ask-v1 unchanged in both shapes.
  - `jev.build_severity(question, prompt, *, model=MODEL, order=None) -> dict`.
  - `jev.validate` checks a choice is a string before membership; malformed choices or probabilities raise `jev.Invalid`.
  - `jev.severity_of(answers) -> Severity`: the validated choice, else `"high"`.
  - Every `AskResponse.severity`: validated value; `"high"` on ERROR, cancellation, free NONE (no Jev call), malformed reply.
- [ ] **Step 1: Failing tests:** both shapes × both prompt versions (exact key sets); `test_severity_order_override`; `test_validate_rejects_nonstring_choice`; `test_severity_of_fails_closed`; pipeline: `test_severity_reported`, `test_severity_high_on_error`, `test_severity_high_on_free_none`, `test_severity_high_on_cancel_after_low_pick`, `test_late_claude_error_keeps_high`. Update the in-process and native-HTTP fakes to answer `severity` explicitly (never as a passage).
- [ ] **Step 2:** Run; expect failures. **Step 3:** Implement. **Step 4:** Suite OK; existing PASS/QUOTED tests still PASS. **Step 5:** Commit with the new prompt and config hashes.

### Task 6: Context through services and pipeline; candidates, provenance, debug

**Files:**
- Modify: `app/server.py` (`Services` protocol), `app/services.py`, `app/pipeline.py`
- Test: `tests/test_pipeline.py`, `tests/test_services.py`, `tests/test_server.py`

**Interfaces:**
- Produces: `Services.ask`, `RealServices.ask` and `Pipeline.ask` take `vehicle: str | None = None, job: str | None = None` keyword arguments, and the sidecar `/ask` handler forwards them. `vehicle` must be a concrete corpus vehicle and `job` an existing document stem (else `ServiceError` 422 `invalid_input`). `job` never affects retrieval. Ambiguous → verdict NONE, `candidates` filled, no Claude call. Every response echoes `vehicle` and `job`, fills `Source.vehicle/system/section_body/citation_offset`, and `debug` (probabilities per question, timings, `costs` from `usage`, `total_cost_usd` None when any attempted stage is unknown). Finalisation on ERROR or cancellation forces severity high and clears `candidates` and `board`.
- [ ] **Step 1: Failing tests:** `test_ambiguous_returns_candidates_and_no_claude`; `test_vehicle_set_answers` (PASS from `front-brake-pads#6`); `test_route_forwards_vehicle` (sidecar route → fake services receives `vehicle="Tarn sedan"`); `test_unknown_vehicle_and_job_rejected`; `test_context_echoed`; `test_source_offsets_map` (a Claude citation's `start_char_index - citation_offset` lands on the cited sentence in `section_body`); `test_debug_cost_unknown_vs_zero`; `test_reasons_in_debug` (the two split cases from Task 4).
- [ ] **Step 2:** Run; expect failures. **Step 3:** Implement. **Step 4:** Suite OK. **Step 5:** Commit.

### Task 7: Roster, board store and notes

**Files:**
- Create: `app/roster.py`, `app/board.py`, `roster.example.json`
- Modify: `app/paths.py` (`DataPaths.board` = `<data-dir>/board.sqlite3`)
- Test: `tests/test_roster.py`, `tests/test_board.py`

**Interfaces:**
- Produces:
  - `roster.Employee(id, name, role: Literal["technician","lead"], bay)`; `roster.load(path)` rejects duplicates and unknown roles. `roster.example.json`: fictional `4417 Jordan R. technician Bay 3`, `5120 Dana M. lead Bay 1`, `3301 Chris P. technician Bay 2`, `2208 Priya S. technician Bay 4`.
  - `board.SqliteBoardStore(path)`; all writes in one transaction each, `closing()` on every connection, no vendor call inside a transaction:
    - `create_post(author, question, severity, vehicle, job, system, draft_key) -> dict`: idempotent on `draft_key` (repeat submission returns the existing post); returns the stored post including `id` and `severity`.
    - `list_posts(*, status=None, author_id=None, vehicle=None, system=None) -> list[dict]` (each with `answer_count`, `approved: bool`), `get_post(id) -> dict` (answers: approved first, then votes desc, then oldest).
    - `add_answer(post_id, author, text) -> dict`; `vote(answer_id, voter) -> int` (one per voter).
    - `approve(answer_id, lead) -> dict` (one approved per post; replaces a previous approval; `PermissionError` unless `lead.role == "lead"`).
    - `add_note(answer_id, lead, target_doc, docs: dict) -> dict`: only the approved answer; `target_doc` must exist, be synthetic and app-owned (never `osha-brake-clutch-asbestos` or any non-synthetic document), match the post's vehicle (or the post has none and the lead confirmed scope) and system; snapshots the answer text; returns `{note_id, target_doc, text, author, approver, publisher, published_at}` with an immutable never-reused `note_id`.
    - `remove_note(note_id, lead)`; `notes_for(doc) -> list[dict]`.
    - `related(question, vehicle) -> dict | None`: best FTS5 match over post questions within the same vehicle scope with at least two distinct shared content terms; `identical(question, vehicle) -> dict | None`: exact match after lower-casing and whitespace collapse (punctuation, numbers, units, negation and sides preserved) with the same canonical vehicle.
- [ ] **Step 1: Failing tests:** roster; lifecycle; `test_create_post_idempotent`; `test_one_approved_answer`; `test_technician_cannot_approve_or_note`; `test_vote_once`; `test_answer_order`; `test_note_rejects_osha`; `test_note_rejects_other_vehicle` (Tarn post → Larch document refused); `test_note_requires_approved_answer`; `test_note_snapshot_and_undo`; `test_identical_vs_related` ("Where is the red lift binder?" is not identical to "Where is the blue lift binder?"; `related` may link them); `test_related_needs_two_terms`.
- [ ] **Step 2:** Run; expect failures. **Step 3:** Implement. **Step 4:** Suite OK. **Step 5:** Commit.

### Task 8: Board pointer on the NONE path

**Files:**
- Modify: `app/pipeline.py` (constructor takes `board: SqliteBoardStore | None = None`)
- Test: `tests/test_pipeline.py`

**Interfaces:**
- Produces: on a finalised NONE with empty `candidates`, the pipeline sets `response.board` from `board.identical(...)` (with `identical=True`), else `board.related(...)` (`identical=False`), else None. Only `BoardPointer` fields; no answer text exists in the response. The request log row gains `board_post_id` and `board_identical` (no question text).
- [ ] **Step 1: Failing tests:** `test_identical_pointer`; `test_related_pointer`; `test_no_pointer_when_candidates`; `test_no_pointer_on_error_or_cancel`; `test_no_board_text_anywhere` (approve an answer containing the sentinel `"SENTINEL-ANSWER-7731"`; ask the identical question; assert the sentinel is absent from `response.model_dump_json()`).
- [ ] **Step 2:** Run; expect failures. **Step 3:** Implement. **Step 4:** Suite OK. **Step 5:** Commit.

### Task 9: Web launch mode, boundary and route contracts

**Files:**
- Create: `app/web.py`, `app/web_models.py`
- Modify: `app/server.py` (parameterise `PrivateBoundary` with the upload path and an auth policy; sidecar behaviour unchanged)
- Test: `tests/test_web.py`

**Interfaces:**
- Produces:
  - `python -m app.web --data-dir ABS --settings ABS --roster ABS --static ABS [--model-path ABS] [--port 5057]`; relative paths refused. Settings file must be mode 0600. The launcher clears inherited provider environment variables so only the settings file supplies keys.
  - `create_web_app(settings, services, board, roster, static_dir, port) -> FastAPI`. One web pipeline is built with the board and injected into `RealServices`.
  - **Boundary, before routing, body reads or any HTML or asset:** exactly one raw `Host` header equal to `127.0.0.1:<port>` or `localhost:<port>` (forwarded headers ignored), else 400. `GET /` serves `index.html` with `<meta name="shoptalk-token">`, `Cache-Control: no-store`, `Content-Security-Policy: default-src 'self'; frame-ancestors 'none'`. Every `/api/*` call needs one constant-time-checked `Authorization: Bearer <token>` and `X-ShopTalk: 1`; a present `Origin` must be `http://127.0.0.1:<port>` or `http://localhost:<port>`. No CORS headers. Body limits: 2 MiB + 16 KiB for `/api/transcribe` (reusing `MemoryMultipartParser` and the 2 MiB WAV limit), 32 KiB elsewhere.
  - **Identity (role-play):** board writes need `X-Employee-Id` naming a roster entry (else 401); approve and notes need role lead (else 403). The sign-in screen states that roles are simulated.
  - **Routes** (strict Pydantic request and response models in `app/web_models.py`, errors in the existing envelope): `GET /api/health` (HealthResponse), `GET /api/vehicles`, `GET /api/vocabulary`, `POST /api/ask`, `POST /api/transcribe` (multipart: one `request_id`, one `file`; silence, blank text and known non-speech markers return 200 `{"request_id","heard":"","no_speech":true}` instead of 422; other errors unchanged), `POST /api/cancel`, `GET /api/docs?vehicle&system`, `GET /api/docs/{doc}` (sections plus `notes`), `GET /api/search?q&vehicle` → always `{"results":[...], "related":[...], "nothing_matched": bool}` (results: sections matching all content terms; related: the top 5 sections matching any term, ranked by FTS), `POST /api/signin`, `POST /api/board/drafts` (`{question, vehicle, job, system, from_request_id?}` → `{draft_key, severity, already_checked: {documents: int, scope: str} | null}`: severity reuses the Ask's validated severity when the text and context are unchanged from that request, else one `build_severity` call outside any transaction; `already_checked` only for an unchanged recorded Ask miss), `POST /api/board/posts` (`{draft_key}` → stored post), `GET /api/board/posts?status&author_id&vehicle&system`, `GET /api/board/posts/{id}`, `POST /api/board/posts/{id}/answers`, `POST /api/board/answers/{id}/vote`, `POST /api/board/answers/{id}/approve`, `POST /api/board/answers/{id}/note` (`{target_doc}`), `DELETE /api/board/notes/{note_id}`.
  - Model payloads (Jev, Claude) are built from question and corpus text only.
- [ ] **Step 1: Failing tests:** `test_hostile_host_on_html_and_api`; `test_duplicate_host_rejected`; `test_token_html_headers`; `test_api_requires_token_header_origin`; `test_no_cors_headers`; `test_unauthenticated_multipart_rejected_before_parse`; `test_two_second_wav_accepted` (64,044-byte WAV); `test_oversized_stream_413`; `test_no_speech_typed`; `test_route_forwards_vehicle`; `test_draft_severity_server_side` (client cannot send severity; fake Jev high → draft high; malformed → high); `test_draft_already_checked_only_for_unchanged_miss`; `test_post_idempotent`; `test_technician_approve_403`; `test_unknown_employee_401`; `test_search_shape`; `test_payload_has_no_roster_data` (sentinel employee id and name never appear in any fake Jev or Claude payload); `test_relative_paths_refused`.
- [ ] **Step 2:** Run; expect failures. **Step 3:** Implement. **Step 4:** Suite OK; sidecar tests unchanged except Task 3's version literals. **Step 5:** Commit.

### Task 10: Front-end scaffold, tokens, typed client, audio

**Files:**
- Create: `web/package.json`, `web/pnpm-lock.yaml`, `web/vite.config.ts`, `web/svelte.config.js`, `web/tsconfig.json`, `web/playwright.config.ts`, `web/index.html`, `web/src/main.ts`, `web/src/App.svelte`, `web/src/design/tokens.json` (from the design system), `web/scripts/tokens.mjs`, `web/src/design/tokens.css` (generated), `web/src/design/components.css` (the design system's `bundle.css`, with `.st-chips` made horizontally scrollable and `.st-answer .st-btn` given `min-height: var(--size-touch)`), `web/src/lib/types.ts`, `web/src/lib/api.ts`, `web/src/lib/audio.ts`, `web/src/lib/pcm-worklet.js`
- Test: `web/src/lib/api.test.ts`, `web/src/lib/audio.test.ts`, `web/src/design/tokens.test.ts`

**Interfaces:**
- Produces:
  - `package.json`: `"packageManager": "pnpm@12.15.0"`, the header versions, scripts `test` (vitest), `check` (svelte-check), `build`, `e2e` (playwright); Vitest uses the browser resolve conditions for Svelte.
  - `types.ts`: exact mirrors of Task 3 and Task 9 models.
  - `api.ts`: `createApi(fetchImpl = fetch, doc = document)` → `health(), vehicles(), vocabulary(), ask(req), transcribe(requestId, wav), cancel(requestId), docs(f), doc(id), search(q, vehicle), signin(id), draft(b), createPost(draftKey), posts(f), post(id), answer(id, text), vote(id), approve(id), addNote(id, targetDoc), removeNote(noteId)`. `transcribe` sends `FormData` with one `request_id` and one WAV `file` (browser sets the boundary). Every call sends `Authorization`, `X-ShopTalk: 1`, and `X-Employee-Id` when signed in. Non-2xx throws `ApiError {code, message, status}`.
  - `audio.ts`: **Before copying, get Patrick's written OK (his repo has no license file) and record the terms and attribution in the file header and `web/NOTICE.md`.** Then reuse `AudioRecorder`, `encodeWav`, `normalizeSamples`, `validateWav` from `patricklyc/delightfully-desktop@bada4c0`, adding `start(onLimit, onLevel?)` and a `discard()` that stops tracks even if permission resolves later. If Patrick declines, write an equivalent from the spec in Task 11 instead.
- [ ] **Step 1:** Scaffold; `pnpm --dir web install`; commit the lockfile; later runs use `--frozen-lockfile`.
- [ ] **Step 2: Failing tests:** `api.test.ts` (headers, `ApiError`, employee header, multipart shape with one `request_id` and one `file`); `audio.test.ts` (Patrick's cases, `reports_levels`, `discard_after_late_permission_stops_tracks`); `tokens.test.ts` (every `var(--x)` in `components.css` is defined in `tokens.css`).
- [ ] **Step 3:** Run; expect failures. **Step 4:** Implement. **Step 5:** `pnpm --dir web test && pnpm --dir web check && pnpm --dir web build` pass. **Step 6:** Commit.

### Task 11: Ask screen, voice state machine and every answer state

**Files:**
- Create: `web/src/ask/AskScreen.svelte`, `PushToTalk.svelte`, `InputModeSwitch.svelte`, `VehicleChip.svelte`, `AnswerView.svelte`, `Chooser.svelte`, `TooLoud.svelte`, `web/src/lib/session.ts`, `web/src/lib/operation.ts`
- Test: `web/src/ask/AnswerView.test.ts`, `web/src/ask/AskScreen.test.ts`, `web/src/lib/operation.test.ts`

**Interfaces:**
- Produces:
  - `session.ts`: `{vehicle, job, mode, history, employee}`; changing or clearing `vehicle` clears an incompatible `job`; `employee` in `localStorage` with try/catch.
  - `operation.ts`: each transcription, ask and retry gets a fresh UUID; only the active operation's result is applied; a stale result is dropped; `cancel()` cancels the active UUID on the server. Each operation captures `{text, vehicle, job, mode}` at submit; retry reuses that context with a new UUID.
  - Gestures: hold-and-release and tap-tap are exclusive; pointer cancel, lost capture, mode or tab change, and unmount discard the recording and stop tracks.
  - `AnswerView` precedence: ERROR/cancelled → candidates → NONE with board pointer → plain NONE → QUOTED → PASS/RERUN_PASS (rendered alike).
  - Copy, exactly: "Hold to ask", "Release to ask", "It's loud in here.", "Type it instead", "Try again", "Safety rule · read word for word", "Steps from the document, word for word" (QUOTED on step chunks), "Unconfirmed · closest passage", "Not in your shop's documents", "Which vehicle are you on?" (candidates differ only by vehicle), "Which one are you working on?" (otherwise), "Couldn't reach the answer service", "This isn't a no, it just didn't finish. Your question is kept.", "A related question is on the board", "On the board · no answer yet", "On the board · answered, not approved", "On the board · a lead approved an answer", "Post to board", "Browse docs", "Open on board", "Ask again", "Invented test value".
- [ ] **Step 1: Failing tests** (`AnswerView.test.ts`, fixtures per state):
  - PASS: hero number and unit from an answer starting "79 ft-lb", the context vehicle from the response, the synthetic label beside the number, warnings in `.st-panel.is-signal`.
  - QUOTED hazard vs QUOTED steps: different labels; steps rendered as an ordered list.
  - FAIL: `.st-panel.is-caution`.
  - NONE: equal buttons in one `.st-actions`; identical pointer replaces Post with "Open on board" and the status-specific line; related pointer keeps Post; no board answer text renders in any fixture.
  - Candidates: across vehicles, tapping re-asks with that vehicle; on one vehicle, tiles open the passage or prefill an edited question naming the side or job (no re-ask with the same context); no number on any tile.
  - ERROR (HTTP failure, network failure, 200 ERROR, cancellation): retained question, one full-width "Ask again", no board actions.
- [ ] **Step 2: Failing tests** (`AskScreen.test.ts`, `operation.test.ts`): `no_speech` and empty-success transcripts show TooLoud with zero `ask` calls; denied permission, unavailable model and transport failure show their own messages; a late Tarn response after switching to Larch renders with "Tarn sedan" and is not re-labelled; a stale operation's result is dropped; type mode shows up to four vocabulary chips; the vehicle chip lists `vehicles()` plus "Any vehicle".
- [ ] **Step 3:** Run; expect failures. **Step 4:** Implement. **Step 5:** `pnpm --dir web test && pnpm --dir web check`. **Step 6:** Commit.

### Task 12: Board screens (role-play)

**Files:**
- Create: `web/src/board/SignIn.svelte`, `ConfirmPost.svelte`, `Posted.svelte`, `BoardFeed.svelte`, `ThreadView.svelte`, `BoardCard.svelte`, `AnswerCard.svelte`, `NoteDialog.svelte`
- Test: `web/src/board/board.test.ts`

**Interfaces:**
- Produces: sign-in (with the line "Pilot roles are simulated: sign in as any person on the list" and a "Switch person" control in the header); confirm (question exactly as heard, editable or re-said; removable vehicle and job tags; server severity from `draft()`, refreshed after any edit, re-say or context change; "Already checked" only when the draft returned it; no severity control; no anonymous option) → posted (high line when stored severity is high) → feed (filters Open, Mine, Answered, vehicle, system; `*N answers` footer) → thread (approved answer first; answer composer with mic using the Task 11 operation rules; Helpful votes; lead-only Approve and "Add note to document" with target choices limited to valid documents; lead-only "Remove note"). Board tab badge: count of posts by me with answers newer than my last view of that post (last view in `localStorage`), polled every 30 s while visible.
- [ ] **Step 1: Failing tests:** `confirm_has_no_anonymous_or_severity_control`; `edit_refreshes_draft_and_drops_already_checked`; `posted_high_line`; `feed_footer_not_tag`; `thread_lead_first`; `lead_controls_hidden_for_technician`; `note_targets_limited`; `remove_note_for_lead`; `badge_counts_unseen_answers`; `roles_simulated_notice`.
- [ ] **Step 2:** Run; expect failures. **Step 3:** Implement. **Step 4:** `test` and `check` pass. **Step 5:** Commit.

### Task 13: Docs, history and debug

**Files:**
- Create: `web/src/docs/DocsHome.svelte`, `SystemList.svelte`, `DocOutline.svelte`, `PassageView.svelte`, `SearchView.svelte`, `web/src/ask/HistoryList.svelte`, `web/src/ask/DebugDrawer.svelte`
- Test: `web/src/docs/docs.test.ts`, `web/src/ask/history.test.ts`

**Interfaces:**
- Produces: Docs home (search, vehicle chips, 2×2 system tiles, Shop safety always shown); system list with that system's board threads under their own heading; outline with Overview/Step/Hazard/Background labels, the synthetic banner, board notes in a separate labelled "Added from the board" block with provenance, and equal actions "Ask about this" (sets vehicle to the document's concrete vehicle, or keeps the current one for an all-vehicles document, and sets job) and "Post to board"; passage view highlights the cited span using `section_body` and `citation_offset`, falling back to verifying the quoted text before highlighting; search shows "No document mentions …" then `related`; history rows show the saved context and synthetic label, newest first; debug drawer (600 ms long-press on the wordmark) shows verdict, severity, pick, per-question probabilities, shortlist size, reasons, stage timings, per-stage cost with "unknown" distinct from $0, and hashes.
- [ ] **Step 1: Failing tests:** `shop_safety_tile_always`; `background_label`; `synthetic_banner_everywhere`; `notes_separate_with_provenance`; `ask_about_all_vehicle_doc_keeps_vehicle`; `citation_highlight_maps_offset`; `search_related_fallback`; `history_keeps_saved_context`; `debug_unknown_cost`.
- [ ] **Step 2:** Run; expect failures. **Step 3:** Implement. **Step 4:** `test`, `check`, `build` pass. **Step 5:** Commit.

### Task 14: Acceptance, smoke, docs and handoff

**Files:**
- Create: `app/testing_app.py` (test-only app with fake Jev, Claude and Whisper and a seeded board), `web/e2e/*.spec.ts`, `docs/web-app.md`
- Modify: `README.md`, `CLAUDE.md`, `docs/HANDOFF.md` (rewrite whole), `docs/poc-contract.md` (protocol 2 note)

- [ ] **Step 1: Fixture-backed browser acceptance.** `pnpm --dir web build`, then Playwright (Chrome channel) against `app.testing_app` at 390×844 and 360×740: every answer, board and docs state; keyboard navigation and focus ring; measured geometry (paired buttons equal width and height within 1px; tags equal width; no element with a non-zero coloured border on one side only, ignoring full borders); computed colours equal the tokens; the chip row scrolls; the `*N answers` footer is italic; microphone lifecycle with a fake media stream. Screenshots saved to `web/test-results/` for Travis's side-by-side review with the mockups (the implementer does not grade them).
- [ ] **Step 2: Anti-goal probe.** A teammate sees six fixture screens out of context (PASS, QUOTED hazard, FAIL, NONE with identical pointer, NONE with related pointer, ERROR) and answers "is this from the shop documents?" for each; record in `docs/web-app.md`. A pointer screen read as a document answer fails the build.
- [ ] **Step 3: Empty-key boundary smoke.** Absolute temp data dir, absolute roster and static paths, a 0600 blank settings file, clean environment: authenticated health, docs and board reads; a milestone-1 question with a shortlist hit returns 503 `configuration_required`; an unmatched question returns free NONE.
- [ ] **Step 4 (paid, Travis's go-ahead):** only enumerated `evals/first_signal.jsonl` questions; record verdicts and actual spend in `docs/web-app.md`. Voice capture tested separately with consent and the approved local model.
- [ ] **Step 5:** `docs/web-app.md` "Notes for milestones 3 to 5": runners use `app.prompts.load_pick` and the corpus-only pipeline (no board); log prompt, config, corpus and model identities; milestone 5 opens only after the authorised split lock and a freeze checked against run identities; candidate sets and spurious clarification are scored separately from delivered-answer coverage and correctness; an eval's vehicle comes from the row's predeclared context, never its gold; severity sees passages only in the state shape.
- [ ] **Step 6:** Rewrite `docs/HANDOFF.md`; update `README.md` and `CLAUDE.md`; note that protocol 2 breaks the desktop host until it updates.
- [ ] **Step 7:** Both suites pass. Commit. Then, as its own step, `git fetch` and confirm `web-app` is not behind before Travis decides on a push and the PR to Patrick.

---

## Deferred (not in this build)

- Serving lead-approved board answers in Ask, the serving gate, and its evidence: the three production classification paths, a conservative numeric and safety blocker, a fingerprinted passing artifact, blind labels and repeated runs.
- Promotion of board answers into Ask's retrieval, with the snapshot, scope and provenance design.
- Real lead authority (an operator-authorised lead session).
- Real worker free text in sessions, with consent, payload scrubbing and retention rules.
- Split-exposure machinery (salted question digests across installations, custodian adjudication before the lock). In this build the scripted-questions rule keeps held-out rows out of the app.
