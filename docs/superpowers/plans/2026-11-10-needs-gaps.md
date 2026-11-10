# Needs Gaps (Proj 03) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Close the cheapest Proj 03 needs gaps on `web-app`: a synthetic contacts directory in Docs (need 2), a tablet viewport in acceptance (truck tablets), crew words in Docs search (need 5), and in-context "Record a tip" on Board (needs 1 and 4), then record the full needs trace.

**Architecture:** Contacts and crew words are versioned data files validated at startup. Contacts are served by a read-only route; crew words only widen Docs search. Neither reaches Ask, Ask's shortlist, the gates or any model payload. A tip is a board post of `kind = "tip"` whose first answer is the author's own text, written in one transaction with no provider call, so the existing vote, lead approval and Docs-note path carries it. The front end adds a Contacts view, a "Who to call" block and a "Searched for" line, and reuses ConfirmPost (its mic, tags and late-result guards) as the tip composer.

**Tech Stack:** Python 3.13, FastAPI, SQLite (`app/`), Svelte 5 + Vite + Vitest (`web/`), Playwright on installed Chrome (`web/e2e/`).

**Spec:** the Design section below, drawn from Proj 03 ("condensed version 2": Conditions and Top 5 Needs; team Google Doc `1GEOqP9shogjrQrvr3f46vrAEtUkVvki2PFGWxR2lctA`), plus `docs/superpowers/specs/2026-11-09-shoptalk-web-app-design.md` (screens, copy and colour rules this plan keeps). Revision 2 adopts `CODEX_REVIEW-plan-needs.md` (BUILD WITH FIXES, 2026-11-10).

## Design

| Proj 03 need or condition | Gap today | This plan | Honest status after |
|---|---|---|---|
| 2. Know who to contact (P1) | nothing | Tasks 2–3: synthetic directory, "Who to call" on system pages, one contractor hand-off note naming the crew owner | partly closed: lookup, not relationship upkeep |
| Truck tablets (P1) | phone widths only | Task 1: a 1180×820 project | partly closed: layout only, not the mounted device |
| 5. Crew vocabulary and site (P1–P3) | four mishearing aliases | Tasks 4–5: crew words widen Docs search, shown as "Searched for" | partly closed: Docs discovery only; Ask and site conditions open |
| 4. Answer once, reuse (P1, P3, P4) | question posts only | Tasks 6–7: a tip recorded from the job's own page; lead approves; it becomes that job's Docs note | partly closed: readable in Docs; Ask and search do not use it |
| 3. Capture as a byproduct of work | every capture is a deliberate entry | Tasks 6–7 are **in-context manual capture**, not byproduct capture | open: needs a capture point inside an existing routine, observed with users |
| All, written down | summary in HANDOFF | Task 8: `docs/results/needs-trace.md` | — |

Decisions:
- **Tips make no provider call.** A tip is stored `severity = "high"`, `severity_classified = false`, and the route touches no provider. Sending tip text to Jev would be a new vendor data path under the rule that board text never reaches a model payload (CLAUDE.md). Classifying tips needs a separate, recorded decision.
- **Crew words widen Docs search only.** `retrieve.ALIASES` also feeds Ask's shortlist and `gates.py:371` (Patrick's safety logic). No glossary screen or route in this pass: the words show where they were used.
- **Tips are team mode only.** Session mode accepts only scripted lines; the button is hidden, the route refuses, and the test app gets the launcher's separate session board.
- **Contacts are invented**, phones 555-0100 to 555-0199 only.

## Global Constraints

- Every value in `corpus/` is invented; `corpus/contacts.json` says so in its `note`; every contacts surface is labelled `Synthetic contacts`.
- Board text, contacts and crew words never reach Ask, the Ask shortlist, the gates, a model payload or the request log.
- `retrieve.ALIASES`, `retrieve.terms`, `app/gates.py` and `prompts/gates-v1.txt` do not change.
- Session mode accepts only scripted lines (`app/catalog.py`).
- Copy has no em dashes. Red (`is-danger`) is for an outage only. Tags stay 70px, paired buttons 46px, severity and status sizes unchanged.
- Every wire-shape change updates its JSON fixtures (`tests/fixtures/web/`, compared key-for-key in `tests/test_web.py` and `web/src/lib/api.test.ts`) in the same task.
- Tests first; before each commit: `uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t .` and `pnpm --dir web test && pnpm --dir web check`. At the end of Tasks 1, 3, 5 and 7 also `pnpm --dir web build && pnpm --dir web e2e`.
- Never read `.env`, never open `evals/pool.jsonl`, no paid or vendor calls, never push.
- `app/testing_app.py` stays test-only.

## Review Focus

1. **Draft-key reuse across kinds or scope:** a question request reusing a tip's author and key (or the reverse), or the same key with a changed vehicle, job or system, is 409 and never returns the other row (Task 6 `test_draft_key_conflicts_across_kinds_and_scope`).
2. **No path from a tip to an Ask pointer:** neither the server's `identical`/`related` nor the browser's `onCommitted` pointer (Task 6 `test_tips_are_never_an_ask_pointer`, Task 7 "a saved tip never marks an Ask answer as posted").
3. **Session isolation in the test app:** a team tip or its note is invisible to the session feed, thread and Docs (Task 6 `test_testing_app_session_board_is_separate`).
4. **An interrupted tip:** a typed tip survives a tab change and returns; Cancel and Switch person clear it; no-speech dictation keeps the field (Task 7).
5. **Vehicle and job scope:** a tip drafted from an all-vehicles job carries no vehicle, so its note has a target; contacts filter exactly by vehicle and system (Tasks 2, 3, 7).

---

### Task 1: Tablet viewport in acceptance

**Files:**
- Modify: `web/playwright.config.ts` (projects, webServer), `web/e2e/helpers.ts:11-14` (PORTS), `web/e2e/checks.spec.ts:35-39,57-105`

**Interfaces:**
- Produces: Playwright project `"1180x820"`, ports team 5064, session 5065.

- [ ] **Step 1:** Add the project and `server("team", 5064), server("session", 5065)`; add `"1180x820": { team: 5064, session: 5065 }` to PORTS.
- [ ] **Step 2:** In `checks.spec.ts` "horizontal overflow", plant `.head { width: 2000px; }` (wider than any viewport) so the planted defect still overflows at 1180px. For the chip-row wheel and touch tests, first assert the target chip starts outside the row's visible box; where a viewport shows every chip, plant a controlled overflowing row (`.st-chips { width: 200px; }`) instead of skipping. Keep a separate assertion that the real chip row at 1180px shows every chip with no overflow.
- [ ] **Step 3:** `pnpm --dir web build && pnpm --dir web e2e`. Expected: all pass in three projects.
- [ ] **Step 4:** Commit `Needs gaps 1: tablet viewport; overflow plants exceed every viewport`.

### Task 2: Contacts data and route

**Files:**
- Create: `corpus/contacts.json`, `app/contacts.py`, `tests/test_contacts.py`
- Modify: `app/web_models.py` (Contact, ContactsResponse), `app/web.py` (`create_web_app(..., catalog, contacts, mode, ...)`, route, `launch` loads contacts), `app/testing_app.py:315-324`, `tests/test_web.py:176-186` (`make_app`), `tests/fixtures/web/` (new `contacts.json` fixture)

**Interfaces:**
- Produces: `contacts.load(path: Path | None = None, *, systems: set[str], vehicles: set[str]) -> tuple[Contact, ...]`, default path `resource_path("corpus/contacts.json")`; `@dataclass(frozen=True) Contact(id: str, name: str, kind: str, phone: str, hours: str, systems: tuple[str, ...], vehicle: str, owner: str, note: str)` where `vehicle` is a corpus vehicle or `"all vehicles"` and `owner` is the roster name of the crew member who keeps the relationship; `GET /api/contacts?system=&vehicle=` → `ContactsResponse(contacts: list[Contact], synthetic: Literal[True])`, filtered by the existing `context()` check; a vehicle filter keeps that vehicle's rows plus `all vehicles` rows.

File shape: `{"version": "contacts-v1", "note": "SYNTHETIC. Every name, number and note is invented.", "contacts": [...]}`, 7 rows: kinds `Parts supplier`, `Tow`, `Tool repair`, `Waste hauler`, `Safety line`, `Brake machine shop` (Tarn sedan only), `Truck parts` (Larch pickup only); phones `555-0101` to `555-0107`; every system in the systems map appears at least once. One row (the brake machine shop) is a contractor whose `note` says when to call it and that its owner handles the hand-off ("Rotor resurfacing we do not do in-house. Call before noon for next-day; Dana keeps this account").

- [ ] **Step 1: Failing tests** in `tests/test_contacts.py`: `test_bundled_contacts_load_and_are_synthetic` (7 rows, unique ids, phones `^555-01\d\d$`, systems in the map, `note` starts `SYNTHETIC`, every `owner` is a roster name); `test_load_refuses_bad_rows` (phone `415-555-2671`, unknown system, unknown vehicle, duplicate id, missing field: each `ValueError`); `test_contacts_are_not_in_the_index` (no chunk text in a freshly built index contains any contact name).
- [ ] **Step 2:** Run `uv run --locked python -m unittest tests.test_contacts -v`. Expected: ImportError.
- [ ] **Step 3:** Implement `app/contacts.py` and the file.
- [ ] **Step 4: Failing route tests** in `tests/test_web.py`:
  - `test_contacts_filter_by_vehicle_and_system`: exact id lists for no filter (7), `vehicle=Tarn sedan` (5 shop-wide + Tarn row, no Larch row), `vehicle=Larch pickup` (5 + Larch row, no Tarn row), `system=Brakes` alone, and `system=Brakes&vehicle=Larch pickup`; unknown vehicle or system → 422; `synthetic` true; response keys match the new fixture.
  - `test_contacts_never_reach_ask`: build the app with a contacts file holding `CONTACTSENTINEL Parts`; first assert `GET /api/contacts` serves it; then run the known Tarn PASS Ask (both fakes called, `len(self.c.calls) == 1`); the sentinel is absent from `json.dumps(self.j.calls)`, `json.dumps(self.c.calls)` and `self.log_bytes()`.
- [ ] **Step 5: Wire the route:** `launch` and `testing_app.build` call `contacts.load(systems=..., vehicles=...)` once from the loaded systems map and corpus vehicles and pass it to `create_web_app`; the route filters in memory.
- [ ] **Step 6:** Run the two files, then the full suite. Expected: OK.
- [ ] **Step 7:** Commit `Needs gaps 2: synthetic contacts and GET /api/contacts`.

### Task 3: Contacts in Docs

**Files:**
- Create: `web/src/docs/ContactsView.svelte`
- Modify: `web/src/lib/types.ts`, `web/src/lib/api.ts` (`contacts`), `web/src/shell.ts:11` (`DocsApi` adds `"contacts"`), `web/src/docs/docs.ts` (DocsView `{ kind: "contacts" }`), `web/src/docs/Docs.svelte`, `web/src/docs/DocsHome.svelte`, `web/src/docs/SystemList.svelte` (its API pick adds `contacts`), typed test doubles in `docs.test.ts`
- Test: `web/src/docs/docs.test.ts`; e2e step in `web/e2e/docs.spec.ts`

**Interfaces:**
- Consumes: `GET /api/contacts` (Task 2).
- Produces: `api.contacts(p?: { system?: string; vehicle?: string }): Promise<ContactsResponse>`.

Copy: below the four system tiles (grid unchanged), one full-width row button `Contacts · who to call` with the sub-line `Synthetic contacts`; view heading `Contacts` with the label `Synthetic contacts`; system page block heading `Who to call` with the same label; each row: name, kind, phone as plain text (no `tel:`), hours, `Kept by <owner>`, note.

- [ ] **Step 1: Failing vitests:** "the Contacts row opens the directory, grouped by kind, labelled Synthetic contacts, with no tel: link"; "the Docs vehicle filter scopes the directory" (Larch chip → `contacts({ vehicle: "Larch pickup" })`; All vehicles → `contacts({})`); "a system page lists who to call for its system and the current vehicle filter" (Brakes + Tarn chip → `contacts({ system: "Brakes", vehicle: "Tarn sedan" })`, renders exact rows, the label, and nothing when the list is empty); "a failed directory load shows the outage pattern inside the view only".
- [ ] **Step 2:** `pnpm --dir web exec vitest run src/docs/docs.test.ts`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** e2e in `docs.spec.ts`: open Docs, open Contacts, see `Synthetic contacts` and a `555-01` number; open Brakes and see `Who to call`; `expectClean`; screenshots `docs-contacts`, `docs-system-contacts`.
- [ ] **Step 5:** `pnpm --dir web test && pnpm --dir web check && pnpm --dir web build && pnpm --dir web e2e`.
- [ ] **Step 6:** Commit `Needs gaps 3: Contacts in Docs and who to call on system pages`.

### Task 4: Crew words for Docs search

**Files:**
- Create: `prompts/glossary-v1.json`, `app/glossary.py`, `tests/test_glossary.py`
- Modify: `app/services.py:397-439` (`search`), `RealServices.__init__` (load once), `app/web_models.py` (`SearchResponse.searched_for: list[CrewWord]`, `CrewWord(term: str, means: list[str])`), search fixture in `tests/fixtures/web/`

**Interfaces:**
- Produces: `glossary.load(path: Path | None = None) -> Glossary`, default `resource_path("prompts/glossary-v1.json")`; `@dataclass(frozen=True) Glossary(version: str, note: str, terms: dict[str, tuple[str, ...]])`; `RealServices(..., glossary: Glossary | None = None)` loads the default when None; `SearchResponse.searched_for` lists each crew word the query used, in query order, once each.

File: `{"version": "glossary-v1", "note": "Crew words for Docs search. Invented for the demo shop.", "terms": [{"term": "juice", "means": ["fluid"]}, {"term": "antifreeze", "means": ["coolant"]}, {"term": "tranny", "means": ["transmission fluid"]}, {"term": "atf", "means": ["transmission fluid"]}, {"term": "mask", "means": ["respirator", "n95"]}, {"term": "tires", "means": ["wheel"]}]}`. A meaning is a word or a phrase of words matching `[a-z0-9]+( [a-z0-9]+)*`; a phrase is searched as an FTS phrase.

- [ ] **Step 1: Failing tests** in `tests/test_glossary.py`:
  - `test_terms_are_absent_and_meanings_present` (known-answer anchor on the real corpus, through the FTS tokenizer on a fresh index): every term has zero FTS hits; every meaning has at least one.
  - `test_load_refuses_bad_terms`: multiword term, uppercase term, a `retrieve.STOPWORDS` term, empty `means`, a meaning with punctuation or a quote, duplicate term: each `ValueError`.
  - `test_ask_paths_are_untouched`: after `glossary.load()`, no term is a key of `retrieve.ALIASES`; `retrieve.terms("brake juice") == ["brake", "juice"]`; `"fluid" not in gates.request("how much brake juice", [], gates.VOCAB).parts`.
- [ ] **Step 2:** Run. Expected: ImportError.
- [ ] **Step 3:** Implement: each word's search group is `[word, *ALIASES.get(word, ()), *glossary.terms.get(word, ())]`, every member quoted as today.
- [ ] **Step 4: Failing route tests** in `tests/test_web.py`:
  - `test_search_expands_crew_words`: `q=Juice?` returns a `brake-fluid-flush` hit and `searched_for == [{"term": "juice", "means": ["fluid"]}]`; a harness built with `Glossary(version="t", note="", terms={})` returns `nothing_matched: true` for the same query (the expansion is what found it); `q=brake fluid` has `searched_for == []`.
  - `test_crew_word_ranks_the_intended_job`: `q=atf&vehicle=Tarn sedan`: the first result is a `transmission-fluid-service` chunk and no `brake-fluid-flush` chunk is among `results`.
- [ ] **Step 5:** Full suite including `tests/test_gates.py`. Expected: OK.
- [ ] **Step 6:** Commit `Needs gaps 4: crew words widen Docs search only`.

### Task 5: Crew words shown in Docs search

**Files:**
- Modify: `web/src/lib/types.ts` (`SearchResponse.searched_for`), `web/src/docs/SearchView.svelte`, api fixture usage in `web/src/lib/api.test.ts`
- Test: `web/src/docs/docs.test.ts`; e2e step in `web/e2e/docs.spec.ts`

Copy: one plain-text line per crew word above the results, `Searched for "juice" as: fluid` (meanings joined with `, `), never a status colour.

- [ ] **Step 1: Failing vitests:** "search says what a crew word was searched as"; "no line when nothing was expanded".
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** e2e: Docs search for `brake juice` shows the line and a brake fluid flush result; `expectClean`.
- [ ] **Step 5:** `pnpm --dir web test && pnpm --dir web check && pnpm --dir web build && pnpm --dir web e2e`.
- [ ] **Step 6:** Commit `Needs gaps 5: Docs search shows what a crew word was searched as`.

### Task 6: Tips on the board (backend)

**Files:**
- Modify: `app/board.py` (schema, migration, `create_tip`, shared key-conflict check, `identical`/`related` filter, post dicts gain `kind` and `latest_reply_at`), `app/web_models.py` (`Post.kind`, `Post.latest_reply_at`, `TipRequest`), `app/web.py` (`POST /api/board/tips`; `create_post` uses the shared conflict check), `app/testing_app.py:300` (session board file), fixtures `post`, `posts`, `thread` and a new `tip`
- Test: `tests/test_board.py`, `tests/test_web.py`, `tests/test_pipeline.py` (BoardPointerTests), `tests/test_testing_app.py`

**Interfaces:**
- Produces: `class DraftConflict(ValueError)` in `app/board.py`; `SqliteBoardStore.create_tip(author, text, vehicle, job, system, idempotency_key) -> dict` (kind `"tip"`, severity `"high"`, `severity_classified` false, one answer by the author with the same text, inserted only when the post row is new); `create_post(...)` and `create_tip(...)`, inside their write transaction, raise `DraftConflict` when a row already exists for `(author_id, idempotency_key)` whose kind, `normalise(text)`, vehicle, job or system differs, and return the existing row when all match; `latest_reply_at`: the newest answer not written by the post's author, or None; wire `Post.kind: Literal["question", "tip"]` (always sent), `Post.latest_reply_at: str | None`; `TipRequest(text: Reply, vehicle, job, system, idempotency_key)` reusing `app/web_models.py`'s stripped non-empty `Reply` type; `POST /api/board/tips` → `Post`; `DraftConflict` → 409 `invalid_input` "This draft key was used for another draft."
- Schema: `kind text not null default 'question'` in `create table posts`; after `executescript(SCHEMA)`, on one connection under `BEGIN IMMEDIATE`, add the column when `pragma table_info(posts)` lacks it.

- [ ] **Step 1: Failing store tests** in `tests/test_board.py`:
  - `test_tip_is_a_post_with_its_own_answer`: kind `"tip"`, severity `"high"` unclassified, one self-answer, status `"answered"`, `latest_reply_at` None; a lead's `approve` then `add_note` on the tip's job document works.
  - `test_tip_rolls_back_when_its_answer_fails`: with the answer insert forced to fail (patch the connection's execute for the answers insert in a scratch store), no post row remains.
  - `test_draft_key_conflicts_across_kinds_and_scope`: tip then question with the same author, key and text → `DraftConflict`; question then tip → `DraftConflict`; same kind and text with changed vehicle, job or system → `DraftConflict`; exact repeat returns the first row and adds no second answer.
  - `test_kind_migration_keeps_old_boards`: a file built with the old schema holding a post, an answer and a note; open it twice concurrently (two `SqliteBoardStore` constructors from two threads) and again after; no error; rows read `kind == "question"`; answer links and the note survive.
  - `test_tips_are_never_an_ask_pointer`: with a tip on scope (Tarn sedan, rear-brake-pads) whose two-word text equals an Ask question, `identical` and `related` return None; with an equal question post added, `identical` returns that question.
  - `test_latest_reply_at_ignores_the_author`: a self-answer leaves it None; a later peer answer sets it.
- [ ] **Step 2:** `uv run --locked python -m unittest tests.test_board -v`. Expected: FAIL.
- [ ] **Step 3:** Implement the store changes.
- [ ] **Step 4: Failing route tests** in `tests/test_web.py`:
  - `test_team_tip_route_makes_no_provider_call`: in a harness with `clients=None` and empty settings, a tip saves (200, `kind: "tip"`, `answer_count: 1`, severity `"high"`), no provider client is constructed (patch `make_jev_client` to raise), and no request-log row is written; blank and whitespace-only text are 422 with no row.
  - `test_post_route_conflicts_on_scope`: the existing question route now returns 409 for the same key with a changed vehicle (this also closes Codex backend review P2 "Post retries compare only the question").
  - `test_session_refuses_tips` (SessionTests): 422 `not_in_script`; no post, no answer, no provider setup.
  - `test_tip_note_stays_out_of_ask_and_search`: after a lead approves a tip containing `TIPSENTINEL` and notes it on its job document, the Docs detail shows it; the sentinel is absent from `/api/search?q=TIPSENTINEL` results, from the Tarn PASS Ask's serialized provider payloads (both fakes called) and from the log bytes.
  - Fixtures: `post`, `posts`, `thread` gain `kind` and `latest_reply_at`; new `tip` fixture.
- [ ] **Step 5:** Implement the route next to `create_post` (`employee`, `context`, job and system resolution as for posts), refusing in session mode first; map `DraftConflict` to 409 in both routes. The question route keeps its `post_for_key` pre-check before the severity call, now comparing kind, text and scope the same way, so a conflicting replay is refused before any paid call; the store's recheck under the write lock covers the race.
- [ ] **Step 6: Test-app isolation** in `tests/test_testing_app.py`: `test_testing_app_session_board_is_separate`: build team and session test apps on one temporary data dir; create a tip and its note in team; the session feed, thread read and Docs detail show neither. Implement by opening `paths.session_board` in session mode, as `launch` does. No tip is seeded.
- [ ] **Step 7:** Full suite. Expected: OK.
- [ ] **Step 8:** Commit `Needs gaps 6: tips are local board posts with the author's own answer; draft keys bind kind and scope`.

### Task 7: Record a tip (front end)

**Files:**
- Modify: `web/src/lib/types.ts`, `web/src/lib/api.ts` (`createTip`), `web/src/shell.ts` (BoardApi adds `createTip`; DocsApi unchanged), `web/src/board/board.ts` (`Draft.kind?: "tip"`; badge uses `latest_reply_at`), `web/src/board/Board.svelte`, `web/src/board/BoardFeed.svelte`, `web/src/board/BoardCard.svelte`, `web/src/board/ConfirmPost.svelte`, `web/src/board/Posted.svelte`, `web/src/board/ThreadView.svelte`, `web/src/docs/DocOutline.svelte` (entry point), `web/src/Shell.svelte` (hand-off and pointer guard)
- Test: `web/src/board/board.test.ts`, `web/src/docs/docs.test.ts`; e2e in `web/e2e/board.spec.ts`

**Interfaces:**
- Consumes: `POST /api/board/tips`, `Post.kind`, `Post.latest_reply_at` (Task 6).
- Produces: `api.createTip(body: TipRequest): Promise<Post>`; Shell hand-off `onRecordTip(scope: { vehicle: string | null; job: string })` from Docs.

Entry points (team mode, signed in; hidden in session mode): a job's outline in Docs shows `Record a tip for this job`, which opens Board's composer with that job and the Docs vehicle filter, dropping the vehicle when the job's document is for all vehicles; the Board feed shows `Record a tip` with the session's current vehicle and job. A tip draft carries no Ask `from` or `asked`. ConfirmPost renders the tip variant when `draft.kind === "tip"`: heading `Record a tip`, helper `Say what you'd tell a new hire. A lead checks it before it goes in the docs.`, field label `Tip`, submit `Save tip` (disabled while empty or dictating). Posted for a tip: `Tip saved · a lead checks it before it goes in the docs` with `View tip` (opens the thread). Cancel returns to the Board feed. Feed and thread show a neutral `Tip` tag (70px) beside the existing severity and status; the thread keeps the simulated-role labels. Shell's `posted()` sets an Ask pointer only for a returned `kind === "question"`. The Board view keeps an unsent tip's text when the tab changes; Cancel, Save and Switch person clear it.

- [ ] **Step 1: Failing vitests:**
  - board.test.ts: "Record a tip from the feed saves a typed tip with the session's scope and no Ask origin"; "a dictated tip lands in the field and nothing is sent until Save tip"; "a no-speech tip dictation keeps a non-empty field and shows the too-loud prompt"; "Save tip is disabled while dictating"; "a tip that saves after Switch person never signs the new person out or takes over the view"; "Posted for a tip offers View tip, which opens the thread"; "Cancel on a tip returns to the feed"; "a typed tip survives a tab change and returns; Cancel and Switch person clear it"; "a tip shows the Tip tag in the feed and thread, and a lead can approve it"; "a saved tip never marks an Ask answer as posted"; "the badge ignores a lone self-answer and lights for a later peer reply"; "session mode has no Record a tip".
  - docs.test.ts: "a job outline offers Record a tip for this job with the job and vehicle filter"; "an all-vehicles job's tip carries no vehicle".
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** e2e in `board.spec.ts`, team mode: from Docs open the rear brake pads outline with the Tarn filter, `Record a tip for this job`, type a unique text, Save tip, View tip; Switch person to the lead, open the Answered filter, approve the tip's answer, add the note to the rear brake pads document with the confirmed scope; open that Docs outline and assert the unique text in the note block with its provenance and the existing "Ask never uses it" line; add the tip thread and the note to the existing out-of-context probe screenshots; `expectClean`.
- [ ] **Step 5:** `pnpm --dir web test && pnpm --dir web check && pnpm --dir web build && pnpm --dir web e2e`.
- [ ] **Step 6:** Commit `Needs gaps 7: Record a tip from a job's page or the Board`.

### Task 8: Needs trace of record, docs and handoff

**Files:**
- Create: `docs/results/needs-trace.md`
- Modify: `docs/web-app.md` (routes `/api/contacts`, `/api/board/tips`; `Post.kind`, `Post.latest_reply_at`, `SearchResponse.searched_for`; `/api/script` variants; tips store no severity call; the test app's session board), `docs/superpowers/specs/2026-11-09-shoptalk-web-app-design.md` (Known deviations: tips, contacts, crew words), `docs/HANDOFF.md` (full rewrite per CLAUDE.md)

- [ ] **Step 1:** Write `needs-trace.md`: one row per Proj 03 need and per observed condition (P1–P3, P4, P5), with status (met, partly met, open), the screen or file, and the evidence (test name or screenshot). Limits at the top: design-level and offline; one author wrote the corpus, the trace and the tests; not user-tested. Need 3 stays **open** (in-context manual capture is not byproduct capture). Future work: a capture point inside an existing routine (job wrap-up), photo input, wake word or ring, site and condition records (tide), Ask reuse of approved answers (key decision), cross-site access (localhost bind), operation under traffic control.
- [ ] **Step 2:** Update the docs and rewrite the handoff. Check the added lines only: `git diff -U0 <BASE> -- docs web/src | grep '^+' | grep -n "—"` prints nothing, where `<BASE>` is the commit before Task 1 (the build ledger records it).
- [ ] **Step 3:** Commit `Needs gaps 8: needs trace of record, route docs and handoff`.
