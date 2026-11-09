# ShopTalk Web App Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A phone-first ShopTalk web app, served by the existing FastAPI backend, with voice and text ask, every answer state, a question board with a severity lead gate, and docs browsing, matching the approved Workbench mockups.

**Architecture:** Patrick's `uv-fastapi` backend (pipeline, Jev and Claude clients, Whisper) gains protocol 2, a severity question in the one Jev pick request, vehicle-scoped retrieval, rebuilt context gates, a SQLite board store and a web launch mode that serves a Svelte build from `web/dist` on `127.0.0.1:5057`. The front end is Svelte 5 + Vite + TypeScript, styled from the ShopTalk design-system tokens.

**Tech Stack:** Python 3.13 (uv, `uv.lock`), FastAPI 0.162, Starlette 0.52.1, SQLite FTS5, pywhispercpp 1.5.1; Node 26 + pnpm, Svelte 5.57.3, Vite 8.3.5, TypeScript 5.9.3, Vitest 5.0.5, @testing-library/svelte 5.4.2, jsdom 30.1.3.

**Spec:** `docs/superpowers/specs/2026-11-09-shoptalk-web-app-design.md`. Mockups: `.superpowers/brainstorm/64133-1794248270/content/workbench-states-v6.html` and `board-and-docs-v3.html` (git-ignored; the hosted copy is https://shoptalk-mockups.vercel.app). Design system: https://claude.ai/artifact/3s2V5ALvMspxjHouaqtmgr (its `tokens.json`, `README.md` and `components/bundle.css` are the visual source of truth).

## Global Constraints

- Every value in `corpus/` is invented; the synthetic banner shows on every passage and document view.
- Tests come first. The suite passes with `uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t .` before any paid run. Offline tests make no network calls.
- Every Jev reply goes through `jev.validate` before anything reads it; a failed reply is an ERROR, never a hit or a miss. Jev stays pinned to `jev-1.13.0`.
- Chunk ids stay positional (`<file stem>#<n>`). No task reorders or inserts corpus sections. `tests/test_db.py` guards the gold ids.
- Board content and promotions never enter `corpus/` or any eval run.
- Keys live only in `.env` (0600). The page never sees a key. Audio goes only to local Whisper.
- Bind `127.0.0.1` only. No CORS. No hosting.
- Paid calls (Jev, Claude) need Travis's go-ahead in the session. Offline tests use fake transports.
- `docs/HANDOFF.md` is rewritten whole when state changes, never appended.
- Design rules from review: no coloured left-edge bars, no pill for an answer count (italic `*N answers` line), equal-size paired buttons, yellow = definitive, orange = not definitive, red = outage only.
- Commits end with the attribution lines from the session; no push without Travis, and `git fetch` + behind-check as its own step before any push.

## Review Focus

1. **No vehicle set, same job on both vehicles** ("front caliper bracket bolt torque"): the user expects a "which vehicle?" choice, never one vehicle's number. Test in Task 4.
2. **Empty or noise-only transcript:** the user expects the too-loud prompt and no ask sent. Test in Task 13.
3. **Severity answer missing or malformed, or the pick request errors:** the question must be treated as high, so no board answer leaks into Ask. Test in Task 5.
4. **Board serving with the gate flag off, or on a high post:** no board answer text ever appears in an ask response. Test in Task 9.
5. **A technician (or unknown ID) calling approve or promote:** refused with 403, nothing changes. Test in Task 10.

---

### Task 1: Merge milestone 2 and get a green suite on macOS

**Files:**
- Modify: `CLAUDE.md`, `README.md`, `docs/HANDOFF.md` (merge conflicts), `.gitignore`
- Possibly create: `tests/fixtures/corpus-m1/*.md` (only if Patrick's pipeline tests read the real corpus)

**Interfaces:**
- Produces: branch `web-app` containing the 16-document corpus, `evals/pool.jsonl`, `evals/exempt.txt`, the milestone-2 checks, and Patrick's server, all tests passing.

- [ ] **Step 1:** `brew install uv pnpm` (approved), then `uv sync --locked --python 3.13 --group test`. Expected: `.venv` created, no lockfile change (`git diff --quiet uv.lock`).
- [ ] **Step 2:** `git merge milestone-2`. Expected conflicts in exactly `CLAUDE.md`, `README.md`, `docs/HANDOFF.md`.
- [ ] **Step 3:** Resolve. `CLAUDE.md`: Patrick's command block rewritten for macOS (`uv sync --locked --python 3.13`), the "Rules that are easy to break" list kept from both, the milestone-2 state paragraph kept, and Patrick's session-scoped instructions (no commits, no workers) removed as superseded by this plan. `README.md`: keep Patrick's branch introduction, add one paragraph naming this build. `docs/HANDOFF.md`: take `milestone-2`'s, then rewrite at Task 16.
- [ ] **Step 4:** Add to `.gitignore`: `.superpowers/`, `web/node_modules/`, `web/dist/`.
- [ ] **Step 5:** Run the suite. If tests in `tests/test_pipeline*.py` or `tests/test_services.py` fail only because they read the real `corpus/`, copy the five milestone-1 files from the merge base (`git show a905e30:corpus/<f>`) into `tests/fixtures/corpus-m1/` and pass `corpus_dir=` to `Pipeline` in those tests. Fix nothing else in this task.
- [ ] **Step 6:** Run the suite. Expected: `OK`, with the milestone-2 skip for the unlocked split.
- [ ] **Step 7:** Commit `Merge milestone-2 into web-app; macOS commands`.

### Task 2: `system:` tags and document listing

**Files:**
- Modify: `corpus/*.md` (front matter only), `app/db.py`
- Test: `tests/test_db.py`

**Interfaces:**
- Produces: chunk dicts gain `"system"`; `db.SYSTEMS = ("Brakes", "Fluids & filters", "Electrical", "Shop safety")`; `db.INDEX_VERSION = "parser-2/schema-2"`; `db.list_documents(conn, *, vehicle: str | None = None, system: str | None = None) -> list[dict]` returning `{"doc", "title", "vehicle", "system", "steps": int, "hazards": int}` sorted by system then title, where `vehicle` matches the document's vehicle or `"all vehicles"`.

- [ ] **Step 1: Failing tests** in `tests/test_db.py`:
  - `test_every_document_has_a_known_system`: every `corpus/*.md` parses with `system` in `db.SYSTEMS`.
  - `test_system_assignments`: `front-brake-pads`, `front-brake-pads-larch`, `rear-brake-pads`, `rear-brake-shoes`, `brake-fluid-flush` → Brakes; `oil-change`, `oil-change-larch`, `coolant-drain-refill`, `transmission-fluid-service`, `engine-air-filter` → Fluids & filters; `battery-replacement`, `alternator-replacement` → Electrical; `lift-operation`, `shop-safety`, `shop-waste`, `osha-brake-clutch-asbestos` → Shop safety.
  - `test_list_documents_tarn_brakes`: `list_documents(conn, vehicle="Tarn sedan", system="Brakes")` returns docs `brake-fluid-flush`, `front-brake-pads`, `rear-brake-pads` with steps `4, 6, 6` and hazards `2, 2, 1`.
  - `test_list_documents_includes_shop_wide`: with `vehicle="Larch pickup"`, `system="Shop safety"` returns 4 docs.
  - Existing gold-id test still passes (ids unchanged).
- [ ] **Step 2:** Run; expect failures on the missing `system` key.
- [ ] **Step 3:** Add `system: <name>` to each file's front matter (the assignments above). In `parse_doc`, copy `meta["system"]`, raising `ValueError(f"{stem}: system must be one of ...")` if absent or unknown; add the `system` column to `SCHEMA`; bump `INDEX_VERSION`; implement `list_documents`.
- [ ] **Step 4:** Run the suite; expect OK.
- [ ] **Step 5:** Commit.

### Task 3: Protocol 2 wire types

**Files:**
- Modify: `app/schemas.py`
- Test: `tests/test_schemas.py`, `tests/test_sidecar.py`, `tests/test_server.py` (version literals only)

**Interfaces:**
- Produces (all `WireModel`, `extra="forbid"`):
  - `PROTOCOL_VERSION = 2`; every `Literal[1]` becomes `Literal[2]`.
  - `Severity = Literal["high", "medium", "low"]`
  - `AskRequest`: adds `vehicle: str | None = None`, `job: str | None = None`.
  - `Candidate`: `doc: str, title: str, vehicle: str, section: str, chunk_id: str`.
  - `BoardMatch`: `post_id: int, question: str, severity: Severity, status: Literal["open", "approved"], serve: bool, answer: str | None, approved_by: str | None`.
  - `DebugInfo`: `probabilities: dict[str, float], shortlist_size: int, pick: str | None, reasons: list[str], config_hash: str, corpus_hash: str`.
  - `AskResponse`: adds `severity: Severity | None = None`, `candidates: list[Candidate] = []`, `board: BoardMatch | None = None`, `debug: DebugInfo | None = None`.
  - `Source`: unchanged fields; `provenance` carries `"board, approved by <name>"` for promoted entries.

- [ ] **Step 1: Failing tests** in `tests/test_schemas.py`: `test_protocol_is_2` (`ReadyEvent().protocol_version == 2`; a bootstrap with `protocol_version: 1` is rejected); `test_ask_request_accepts_vehicle_and_job`; `test_ask_response_defaults` (new fields default to `None`/`[]`); `test_board_match_rejects_unknown_status`.
- [ ] **Step 2:** Run; expect failures.
- [ ] **Step 3:** Implement the types; update version literals in `tests/test_sidecar.py` and `tests/test_server.py` from 1 to 2.
- [ ] **Step 4:** Run the suite; OK.
- [ ] **Step 5:** Commit `Protocol 2: vehicle, severity, candidates, board, debug`.

### Task 4: Rebuilt context gates and vehicle-scoped retrieval

**Files:**
- Create: `app/gates.py`
- Modify: `app/pipeline.py` (`_context`, `_unambiguous`, `PARTS`, `SIDES` move to `gates.py`), `app/retrieve.py`
- Test: `tests/test_gates.py`, `tests/test_retrieve.py`

**Interfaces:**
- Produces:
  - `retrieve.shortlist(conn, question, k=12, *, vehicle: str | None = None) -> list[dict]`: when `vehicle` is set, only chunks whose vehicle equals it or `"all vehicles"`.
  - `gates.vocabulary(exempt_path: Path) -> tuple[frozenset[str], frozenset[str]]` returning `(parts, sides)`: sides are the exempt words under the `# vehicles and sides` heading minus vehicle names; parts are every other non-comment word.
  - `gates.context_ok(text: str, chunk: dict, chunks: list[dict], parts, sides) -> bool` (Patrick's `_context` logic over the new vocabulary).
  - `gates.ambiguous_vehicles(text: str, chunk: dict, chunks: list[dict], parts, sides) -> list[dict]`: the non-hazard chunks, one per vehicle, whose document **title** equals the picked chunk's title and whose vehicle differs, when the question names no vehicle; else `[]`. The picked chunk is included first when non-empty.

- [ ] **Step 1: Failing tests** (`tests/test_gates.py`, over the real 16-doc index built in a temp dir):
  - `test_vocabulary_has_corpus_parts`: `"caliper" in parts`, `"coolant" in parts`, `"front" in sides`, `"tarn" not in parts`.
  - `test_same_job_two_vehicles_is_ambiguous`: picked `front-brake-pads#5`, text `"front caliper bracket bolt torque"` → docs `["front-brake-pads", "front-brake-pads-larch"]`.
  - `test_named_vehicle_is_not_ambiguous`: text `"tarn sedan front caliper bracket bolt torque"` → `[]`.
  - `test_different_jobs_not_ambiguous`: picked `rear-brake-pads#6`, text `"lug nut torque"` → `[]` (no other vehicle has a document titled "Rear brake pad replacement"; the rule fires only for the same title).
  - `test_front_question_rejects_rear_pick`: `context_ok("front caliper bracket bolts", rear-brake-pads#5, ...) is False`.
  - `test_gold_pick_survives_gates_on_first_signal`: for each answerable row of `evals/first_signal.jsonl` with one gold chunk, `context_ok(question, gold_chunk)` holds for at least 90% of those rows (compute the count from the file; do not hard-code it); the test prints every failure. (Uses only milestone-1 dev rows; never `evals/pool.jsonl`, whose split is not locked.)
  - `tests/test_retrieve.py::test_vehicle_filter`: `shortlist(conn, "bracket bolt torque", vehicle="Tarn sedan")` contains no chunk with vehicle `"Larch pickup"`.
- [ ] **Step 2:** Run; expect failures.
- [ ] **Step 3:** Implement `app/gates.py`; replace the pipeline's private methods with calls to it; add the `vehicle` filter (SQL `and (c.vehicle = ? or c.vehicle = 'all vehicles')`).
- [ ] **Step 4:** Run the suite; Patrick's existing pipeline tests must still pass (they run on the m1 fixture corpus if Task 1 moved them).
- [ ] **Step 5:** Commit. The commit message names this as a change to Patrick's safety logic for review.

### Task 5: Severity in the Jev request (ask-v2)

**Files:**
- Create: `prompts/ask-v2.json`
- Modify: `app/jev.py`, `app/pipeline.py`
- Test: `tests/test_jev.py`, `tests/test_pipeline.py`

**Interfaces:**
- Produces:
  - `prompts/ask-v2.json`: `ask-v1` plus `"version": "ask-v2"` and `"severity": {"instructions": "If the worker acted on a wrong answer to this question, how bad would it be? Judge the question itself.", "criteria": {"high": "A torque, measurement, capacity, specification, or anything about safety, protective gear or a hazard.", "medium": "The order of steps, which tool or part, or how to do a step.", "low": "Where something is kept, shop routine, or anything that cannot hurt a person or a vehicle."}}`.
  - `jev.build_ask(...)` unchanged signature; adds a `"severity"` choice question when `"severity" in prompt` (shuffled like `type`).
  - `jev.build_severity(question: str, prompt: dict, *, model: str = MODEL) -> dict`: a request with state `question` and the single `severity` question.
  - `jev.severity_of(answers: dict | None) -> Severity`: `answers["severity"]["choice"]` when present and one of the three, else `"high"`.
  - `Pipeline` loads `ask-v2.json`; every `AskResponse` carries `severity` (`"high"` on ERROR, on the free NONE path before any Jev call, and on any malformed severity).

- [ ] **Step 1: Failing tests:**
  - `test_jev.py::test_build_ask_adds_severity_for_v2` (questions keys `{"type","passage","answerable","severity"}`), `test_build_ask_v1_unchanged` (keys without severity), `test_severity_of_fails_closed` (`None`, `{}`, `{"severity": {"choice": "extreme"}}` → `"high"`), `test_build_severity_request_shape`.
  - `test_pipeline.py::test_severity_reported` (fake Jev answering severity `low` → `response.severity == "low"`), `test_severity_high_on_jev_error` (fake transport raises → verdict ERROR, severity high), `test_validate_rejects_missing_severity` (reply lacking the severity key → ERROR, per `jev.validate`).
- [ ] **Step 2:** Run; expect failures.
- [ ] **Step 3:** Implement. Prompt hash changes; note the new hash in the commit message.
- [ ] **Step 4:** Run the suite; OK.
- [ ] **Step 5:** Commit.

### Task 6: Vehicle and job through the pipeline; candidates and debug in the response

**Files:**
- Modify: `app/pipeline.py`, `app/services.py`
- Test: `tests/test_pipeline.py`, `tests/test_services.py`

**Interfaces:**
- Consumes: Task 3 types, Task 4 gates and `shortlist(..., vehicle=)`, Task 5 severity.
- Produces: `Pipeline.ask(text, *, request_id, cancel, vehicle: str | None = None, job: str | None = None) -> AskResponse`; `RealServices.ask(text, *, request_id, cancel, vehicle=None, job=None)`. On an ambiguous pick the verdict is `NONE`, `response.candidates` lists each `Candidate`, and no Claude call is made. `response.debug` is always filled (probabilities from the validated reply, shortlist size, pick id, reasons, hashes). `job` is recorded in the request log only.

- [ ] **Step 1: Failing tests:** `test_ambiguous_returns_candidates_and_no_claude` (fake Jev picks `front-brake-pads#5`, no vehicle; assert two candidates, Claude fake not called, verdict NONE); `test_vehicle_set_answers` (same question with `vehicle="Tarn sedan"`, fake Claude returns a cited answer → PASS, source chunk `front-brake-pads#5`); `test_unknown_vehicle_rejected` (`vehicle="Bus"` → `ServiceError` 422 `invalid_input`); `test_debug_filled`.
- [ ] **Step 2:** Run; expect failures.
- [ ] **Step 3:** Implement; validate `vehicle` against the set of corpus vehicles.
- [ ] **Step 4:** Run the suite; OK.
- [ ] **Step 5:** Commit.

### Task 7: Roster and board store

**Files:**
- Create: `app/roster.py`, `app/board.py`, `roster.example.json`
- Test: `tests/test_roster.py`, `tests/test_board.py`

**Interfaces:**
- Produces:
  - `roster.Employee` (dataclass): `id: str, name: str, role: Literal["technician","lead"], bay: str`.
  - `roster.load(path: Path) -> dict[str, Employee]`; raises `ValueError` on duplicate ids or unknown roles. `roster.example.json` holds four made-up people: `4417 Jordan R. technician Bay 3`, `5120 Dana M. lead Bay 1`, `3301 Chris P. technician Bay 2`, `2208 Priya S. technician Bay 4`.
  - `board.BoardStore` (Protocol) and `board.SqliteBoardStore(path: Path)` with:
    - `create_post(author: Employee, question: str, severity: Severity, vehicle: str | None, job: str | None, system: str | None) -> int`
    - `list_posts(*, status: Literal["open","answered","approved"] | None = None, author_id: str | None = None, vehicle: str | None = None, system: str | None = None) -> list[dict]` (newest first; each with `answer_count`)
    - `get_post(post_id: int) -> dict` (post plus answers: lead-approved first, then by votes desc, then oldest)
    - `add_answer(post_id: int, author: Employee, text: str) -> int`
    - `vote(answer_id: int, voter: Employee) -> int` (idempotent per voter; returns the count)
    - `approve(answer_id: int, lead: Employee) -> None` (one approved answer per post; approving another replaces it; raises `PermissionError` unless `lead.role == "lead"`)
    - `promote(answer_id: int, lead: Employee, target_doc: str, section_type: Literal["step","hazard","train"], heading: str) -> str` (returns chunk id `board:<promotion id>`; only the approved answer; `PermissionError` for non-leads)
    - `unpromote(chunk_id: str, lead: Employee) -> None`
    - `promoted_chunks() -> list[dict]` (chunk dicts shaped like `db` chunks plus `provenance`)
    - `match(question: str, vehicle: str | None) -> dict | None` (best open or approved post by FTS5 over post questions, same tokenizer as `retrieve.terms`; `None` when no content word matches)
  - Board DB file: `DataPaths.board` = `<data-dir>/board.sqlite3`, separate from the index and the log.

- [ ] **Step 1: Failing tests:** roster load and duplicate rejection; post lifecycle; `test_one_approved_answer_per_post`; `test_technician_cannot_approve` and `test_technician_cannot_promote` (raise `PermissionError`, nothing written); `test_vote_idempotent`; `test_answer_order_lead_then_votes`; `test_match_finds_reworded_question` ("rear wheel bearing nut torque" matches a post "What's the torque on the rear wheel bearing nut?"); `test_promote_requires_approved_answer`; `test_promoted_chunk_shape` (id `board:1`, `type` as given, `vehicle`/`system` from the target doc, provenance `"board, approved by Dana M."`).
- [ ] **Step 2:** Run; expect failures.
- [ ] **Step 3:** Implement with `sqlite3`, FTS5 over post questions, `closing()` on every connection (warnings are errors).
- [ ] **Step 4:** Run the suite; OK.
- [ ] **Step 5:** Commit.

### Task 8: Promoted entries in retrieval

**Files:**
- Modify: `app/pipeline.py`, `app/retrieve.py`
- Test: `tests/test_pipeline.py`

**Interfaces:**
- Consumes: `BoardStore.promoted_chunks()`.
- Produces: `Pipeline(..., board: BoardStore | None = None)`. The shortlist merges index results with promoted chunks scored by the same FTS query (promoted entries indexed in an in-memory FTS5 table rebuilt when the promotion set changes). A promoted chunk can be picked and answered like any other; its `Source.provenance` is `"board, approved by <name>"` and `Source.synthetic` is `False`.

- [ ] **Step 1: Failing tests:** `test_promoted_chunk_is_retrievable`; `test_promoted_source_has_provenance`; `test_corpus_hash_unchanged_by_promotion` (`Pipeline.corpus_hash` identical before and after a promotion); `test_evals_do_not_see_promotions` (`evals.first_signal` loads chunks from `db.ingest(corpus/)` only; assert no `board:` id in its chunk set).
- [ ] **Step 2:** Run; expect failures.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run the suite; OK.
- [ ] **Step 5:** Commit.

### Task 9: Board on the NONE path and the gate flag

**Files:**
- Modify: `prompts/config-v1.json` (add `"board_in_ask": false`), `app/pipeline.py`
- Test: `tests/test_pipeline.py`

**Interfaces:**
- Produces: `board.servable(post: dict, *, gate_open: bool) -> bool`: true only when `gate_open`, the post has an approved answer, and `post["severity"] != "high"`. On a NONE verdict the pipeline calls `board.match(text, vehicle)`; when it returns a post, `response.board = BoardMatch(...)` with `serve = servable(...)` and `answer` set **only** when `serve` is true.

- [ ] **Step 1: Failing tests:** `test_flag_off_never_serves` (approved low post, flag false → `board.serve is False`, `board.answer is None`); `test_high_never_serves` (flag true, approved high post → same); `test_low_approved_serves` (flag true → `serve True`, answer text present, verdict still NONE); `test_open_post_points_without_answer`; `test_non_none_verdict_skips_board`.
- [ ] **Step 2:** Run; expect failures.
- [ ] **Step 3:** Implement. The config hash changes; record it.
- [ ] **Step 4:** Run the suite; OK.
- [ ] **Step 5:** Commit.

### Task 10: Web launch mode and API routes

**Files:**
- Create: `app/web.py`
- Modify: `app/server.py` (extract the PrivateBoundary for reuse; no behaviour change to the sidecar), `app/paths.py` (add `board`)
- Test: `tests/test_web.py`

**Interfaces:**
- Consumes: `RealServices`, `SqliteBoardStore`, `roster.load`, `db.list_documents`, `jev.build_severity`.
- Produces:
  - `python -m app.web --data-dir DIR --dotenv PATH --roster PATH [--model-path PATH] [--static web/dist] [--port 5057]`. Binds `127.0.0.1:<port>`.
  - `create_web_app(settings, services, board, roster, static_dir) -> FastAPI`.
  - Session: at launch a 64-hex token is minted; `GET /` serves `static_dir/index.html` with `<meta name="shoptalk-token" content="<token>">` injected; static assets under `/assets/*` need no token.
  - Every `/api/*` request needs `Authorization: Bearer <token>`, `X-ShopTalk: 1`, and a `Host` of `127.0.0.1:<port>` or `localhost:<port>`; otherwise 401 (`unauthorized`) or 400 (`invalid_input` for a bad Host). No CORS headers are ever sent.
  - Identity: board writes need `X-Employee-Id` naming a roster entry (else 401).
  - Routes (JSON; errors use the existing `ErrorResponse`): `GET /api/healthz`; `GET /api/vehicles` (distinct corpus vehicles, excluding `all vehicles`); `GET /api/vocabulary` (the `parts` set from `gates.vocabulary`, sorted, for type-mode suggestion chips); `POST /api/ask` (`AskRequest`); `POST /api/transcribe` (multipart as today); `POST /api/cancel`; `GET /api/docs?vehicle=&system=`; `GET /api/docs/{doc}` (title, vehicle, system, synthetic, sections `[{chunk_id, type, section, body}]`); `GET /api/search?q=&vehicle=` (sections with matched terms; `[]` with `nothing_matched: true` when no content word matches); `POST /api/signin` `{employee_id}` → `{id, name, role, bay}`; `GET/POST /api/board/posts`; `GET /api/board/posts/{id}`; `POST /api/board/posts/{id}/answers`; `POST /api/board/answers/{id}/vote`; `POST /api/board/answers/{id}/approve`; `POST /api/board/answers/{id}/promote` `{target_doc, section_type, heading}`; `DELETE /api/board/promotions/{chunk_id}`.
  - `POST /api/board/posts` takes `{question, vehicle, job, system}`; severity is set server-side by one `jev.build_severity` call (validated; `severity_of` fails closed to high); the client cannot set severity.

- [ ] **Step 1: Failing tests** (`TestClient`, fake services and fake Jev): `test_index_injects_token`; `test_api_requires_token_and_header`; `test_bad_host_rejected`; `test_no_cors_headers`; `test_signin_unknown_id_401`; `test_post_severity_set_server_side` (client sends `"severity": "low"` → 422; fake Jev says high → stored high); `test_post_severity_fails_closed` (fake Jev malformed → stored high); `test_technician_approve_403`; `test_unknown_employee_promote_401`; `test_docs_listing_tarn_brakes`; `test_search_nothing_matched`.
- [ ] **Step 2:** Run; expect failures.
- [ ] **Step 3:** Implement. Map `PermissionError` to 403 `unauthorized`.
- [ ] **Step 4:** Run the suite; OK. Sidecar tests unchanged except the version literal.
- [ ] **Step 5:** Commit.

### Task 11: Severity check set (the gate's evidence)

**Files:**
- Create: `evals/severity_check.jsonl`, `evals/severity_check.py`
- Test: `tests/test_severity_check.py`

**Interfaces:**
- Produces: `evals/severity_check.jsonl`, 30 rows `{"id", "question", "label": "high|medium|low", "planted": bool, "source": "<chunk id or 'logistics'>"}`, 10 per level, written from `corpus/` (not from `evals/pool.jsonl`), with at least 6 `planted: true` high rows (torques, capacities, the hazard rules). `evals.severity_check.score(rows, replies) -> dict` and `run()` (paid; `python -m evals.severity_check`). `score` raises `AssertionError` when every reply is one class, when any planted row comes back below high, or when any reply failed validation; otherwise returns per-level counts and agreement. `run()` writes `evals/out/severity_check.json` with the prompt hash.

- [ ] **Step 1: Failing tests:** `test_all_low_raises` (planted-error test: replies all `low` → raises); `test_planted_high_missed_raises`; `test_invalid_reply_raises`; `test_clean_replies_pass`; `test_rows_balanced` (10 per label, ≥ 6 planted, every `source` chunk id exists).
- [ ] **Step 2:** Run; expect failures.
- [ ] **Step 3:** Write the rows and the scorer. A teammate reviews the labels before the paid run; record the reviewer's name in the file header comment line of a sibling `evals/severity_check.md`.
- [ ] **Step 4:** Run the suite; OK. The paid run happens only with Travis's go-ahead; flipping `board_in_ask` to true is a separate commit after a passing run.
- [ ] **Step 5:** Commit.

### Task 12: Front-end scaffold, tokens, API client, audio

**Files:**
- Create: `web/package.json`, `web/vite.config.ts`, `web/tsconfig.json`, `web/index.html`, `web/src/main.ts`, `web/src/App.svelte`, `web/src/design/tokens.json` (copied from the design system), `web/scripts/tokens.mjs`, `web/src/design/tokens.css` (generated), `web/src/design/components.css` (the design system's `bundle.css`), `web/src/lib/api.ts`, `web/src/lib/types.ts`, `web/src/lib/audio.ts`, `web/src/lib/pcm-worklet.js`
- Test: `web/src/lib/api.test.ts`, `web/src/lib/audio.test.ts`, `web/src/design/tokens.test.ts`

**Interfaces:**
- Produces:
  - `types.ts`: TypeScript mirrors of every protocol-2 model in Task 3 and the board/docs route shapes in Task 10.
  - `api.ts`: `createApi(fetchImpl = fetch, doc = document)` reading the token from `meta[name=shoptalk-token]`, returning `{ask(req), transcribe(wav: Uint8Array), cancel(id), vehicles(), vocabulary(), docs(q), doc(id), search(q, vehicle), signin(id), posts(f), post(id), createPost(b), answer(id, text), vote(id), approve(id), promote(id, b), unpromote(chunkId)}`; every call sends `Authorization`, `X-ShopTalk: 1`, and `X-Employee-Id` when signed in; non-2xx throws `ApiError {code, message, status}`.
  - `audio.ts`: Patrick's `AudioRecorder`, `encodeWav`, `normalizeSamples`, `validateWav` from `patricklyc/delightfully-desktop@bada4c0` (`src/lib/audio.ts`, `src/lib/pcm-worklet.js`), plus `start(onLimit, onLevel?: (rms: number) => void)`. Patrick's repo has no license file: get his OK in the PR and credit him in the file header.
  - `tokens.mjs`: writes `tokens.css` with the Workbench values as `:root` custom properties named exactly as the design-system tokens (`--ground`, `--signal`, `--space-4`, `--radius-md`, `--size-button`, `--font-sans`, ...).
- [ ] **Step 1:** `web/package.json` dependencies at the versions in the header (no Tauri, no Playwright); `pnpm install` produces a new `pnpm-lock.yaml`, committed.
- [ ] **Step 2: Failing tests:** `api.test.ts::sends_token_and_header`, `throws_api_error`, `adds_employee_header_when_signed_in`; `audio.test.ts` (Patrick's existing cases plus `reports_levels`); `tokens.test.ts::every_var_in_components_css_is_defined` (parse `components.css` for `var(--x)` and assert each `--x` is in `tokens.css`).
- [ ] **Step 3:** `pnpm vitest run`; expect failures.
- [ ] **Step 4:** Implement.
- [ ] **Step 5:** `pnpm vitest run && pnpm svelte-check && pnpm build`; expect pass and `web/dist/index.html`.
- [ ] **Step 6:** Commit.

### Task 13: Ask screen and every answer state

**Files:**
- Create: `web/src/ask/AskScreen.svelte`, `PushToTalk.svelte`, `InputModeSwitch.svelte`, `VehicleChip.svelte`, `AnswerView.svelte`, `TooLoud.svelte`, `web/src/lib/session.ts`
- Test: `web/src/ask/AnswerView.test.ts`, `web/src/ask/AskScreen.test.ts`

**Interfaces:**
- Consumes: `api.ask`, `api.transcribe`, `AudioRecorder`.
- Produces: `session.ts` store `{vehicle: string | null, job: string | null, mode: "voice"|"type", history: HistoryEntry[], employee: Employee | null}` (`employee` persisted in `localStorage` with try/catch; the rest in memory). `AnswerView` props `{response: AskResponse, onPost, onBrowse, onPickVehicle, onRetry}`.
- Copy, exactly: "Hold to ask", "Release to ask", "It's loud in here.", "Type it instead", "Try again", "Safety rule · read word for word", "Unconfirmed · closest passage", "Not in your shop's documents", "Which vehicle are you on?", "Couldn't reach the answer service", "This isn't a no, it just didn't finish. Your question is kept.", "From the shop board · not in documents", "On the board · waiting on a lead", "Post to board", "Browse docs", "Open on board", "Ask again".

- [ ] **Step 1: Failing tests** (`AnswerView.test.ts`, fixtures per verdict):
  - PASS: hero number `79` and unit `ft-lb` rendered from an answer beginning `"79 ft-lb"`; warnings rendered in a `.st-panel.is-signal`.
  - QUOTED: passage in `.st-panel.is-signal` with the safety label; no hero number.
  - FAIL: passage in `.st-panel.is-caution`.
  - NONE: two buttons of equal class `st-btn` inside one `.st-actions`; NONE with `board.serve=false` shows "Open on board" and the waiting notice and **no** answer text; NONE with `board.serve=true` shows the board label and answer.
  - Candidates: one tile per candidate, no number on any tile; clicking calls `onPickVehicle(vehicle)`.
  - ERROR: the danger label and one full-width "Ask again".
  - No element anywhere has a left border wider than 1px (`getComputedStyle` over rendered nodes).
- [ ] **Step 2: Failing tests** (`AskScreen.test.ts`): type mode shows up to four suggestion chips from `api.vocabulary()` whose words prefix-match the typed word, and tapping one completes it; the vehicle chip lists `api.vehicles()` plus "Any vehicle"; an empty transcript from a fake `transcribe` shows `TooLoud` and `api.ask` is **not** called; a typed question calls `api.ask` with the session vehicle; the heard line shows the transcript.
- [ ] **Step 3:** `pnpm vitest run`; expect failures.
- [ ] **Step 4:** Implement against the mockups and the design-system classes.
- [ ] **Step 5:** `pnpm vitest run && pnpm svelte-check`; pass.
- [ ] **Step 6:** Commit.

### Task 14: Board screens

**Files:**
- Create: `web/src/board/SignIn.svelte`, `ConfirmPost.svelte`, `Posted.svelte`, `BoardFeed.svelte`, `ThreadView.svelte`, `BoardCard.svelte`, `AnswerCard.svelte`
- Test: `web/src/board/board.test.ts`

**Interfaces:**
- Consumes: `api.signin`, `api.createPost`, `api.posts`, `api.post`, `api.answer`, `api.vote`, `api.approve`, `api.promote`.
- Produces: the board flow from the NONE screen: sign in (if no employee) → confirm (question exactly as heard, editable; removable vehicle and job tags; no severity control) → posted (high-severity line when the stored severity is high) → feed/thread.

- [ ] **Step 1: Failing tests:** `confirm_has_no_anonymous_option`; `confirm_cannot_set_severity`; `posted_shows_high_line_for_high`; `feed_cards_identical_layout` (every card has meta row and tags; count rendered as `.st-card-count` text `*2 answers`, never a tag); `thread_lead_first`; `approve_and_promote_hidden_for_technician`; `promote_dialog_fields` (target doc defaulting to the post's job, section type `step|hazard|train` labelled Step/Hazard/Background, heading prefilled from the question).
- [ ] **Step 2:** Run; expect failures.
- [ ] **Step 3:** Implement. The Board tab badge polls `api.posts({author_id})` every 30 s while the tab is visible.
- [ ] **Step 4:** `pnpm vitest run && pnpm svelte-check`; pass.
- [ ] **Step 5:** Commit.

### Task 15: Docs, history and debug

**Files:**
- Create: `web/src/docs/DocsHome.svelte`, `SystemList.svelte`, `DocOutline.svelte`, `PassageView.svelte`, `SearchView.svelte`, `web/src/ask/HistoryList.svelte`, `web/src/ask/DebugDrawer.svelte`
- Test: `web/src/docs/docs.test.ts`, `web/src/ask/history.test.ts`

**Interfaces:**
- Consumes: `api.docs`, `api.doc`, `api.search`, `session.history`, `AskResponse.debug`.
- Produces: Docs home (search, vehicle chips, 2×2 system tiles, Shop safety always shown); search prefilled from a NONE answer with "No document mentions …" first; outline with section labels Overview/Step/Hazard/Background, the synthetic banner, and two equal actions "Ask about this" (sets `session.vehicle` and `session.job` from the document, then opens Ask) and "Post to board" (opens Task 14's confirm screen with an empty question); passage view scrolled to and highlighting the cited section; history rows; debug drawer opened by a 600 ms long-press on the wordmark.

- [ ] **Step 1: Failing tests:** `shop_safety_tile_always_present` (even with a vehicle filter); `train_sections_labelled_background`; `synthetic_banner_on_outline_and_passage`; `search_nothing_matched_message`; `history_newest_first_with_number_or_tag`; `debug_hidden_until_long_press`.
- [ ] **Step 2:** Run; expect failures.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** `pnpm vitest run && pnpm svelte-check && pnpm build`; pass.
- [ ] **Step 5:** Commit.

### Task 16: End-to-end smoke, docs, handoff, PR prep

**Files:**
- Modify: `README.md`, `CLAUDE.md`, `docs/HANDOFF.md` (rewrite whole), `docs/poc-contract.md` (protocol 2 note)
- Create: `docs/web-app.md` (run instructions)

- [ ] **Step 1:** `cd web && pnpm build`, then `uv run python -m app.web --data-dir data --dotenv .env --roster roster.example.json --static web/dist` with **empty** keys (copy of `.env.example`). Expected: `GET /` 200, `/api/healthz` reports providers unconfigured, a typed ask returns 503 `configuration_required`, Docs and Board work.
- [ ] **Step 2:** Open `http://127.0.0.1:5057` at 390×844 in a browser; walk every mockup screen; screenshot each into `.superpowers/` (ignored) and compare with the mockups.
- [ ] **Step 3 (paid, needs Travis's go-ahead):** with real keys, ask the five Review Focus questions and one PASS, one QUOTED; record verdicts and spend in `docs/web-app.md`.
- [ ] **Step 4:** Rewrite `docs/HANDOFF.md` for a cold reader (date at top); update `README.md` and `CLAUDE.md` commands; note protocol 2 breaks the desktop host until it updates.
- [ ] **Step 5:** Full suites: Python unittest command and `pnpm vitest run`; both pass.
- [ ] **Step 6:** Commit. Then, as its own step, `git fetch` and confirm `web-app` is not behind its upstream before Travis decides on a push and the PR to Patrick.
