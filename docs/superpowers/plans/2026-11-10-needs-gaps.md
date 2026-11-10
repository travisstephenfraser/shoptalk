# Needs Gaps (Proj 03) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Close the cheapest Proj 03 needs gaps on `web-app`: a synthetic contacts "black book" in Docs (need 2), a tablet viewport in acceptance (truck tablets), a crew glossary for Docs search (need 5), and "Record a tip" on Board (needs 3 and 4), then record the full needs trace.

**Architecture:** Contacts and the glossary are versioned data files loaded at startup and served by read-only routes, Docs-side only, like board notes: neither reaches Ask, retrieval for Ask, the gates or any model payload. A tip is a board post of `kind = "tip"` whose first answer is the author's own text, created in one transaction, so the existing vote, lead approval and Docs-note path carries it unchanged. The front end adds Docs views for contacts and the glossary and reuses ConfirmPost (with its mic, tags and late-result guards) for the tip composer.

**Tech Stack:** Python 3.13, FastAPI, SQLite (`app/`), Svelte 5 + Vite + Vitest (`web/`), Playwright on installed Chrome (`web/e2e/`).

**Spec:** the needs trace in this plan's "Design" section, drawn from Proj 03 ("condensed version 2", Top 5 Needs and Conditions; team Google Doc `1GEOqP9shogjrQrvr3f46vrAEtUkVvki2PFGWxR2lctA`), plus `docs/superpowers/specs/2026-11-09-shoptalk-web-app-design.md` (screens, copy and colour rules this plan must keep).

## Design

| Proj 03 need or condition | Gap today | This plan |
|---|---|---|
| 2. Know who to contact ("black book", P1) | nothing | Task 2–3: `corpus/contacts.json`, `GET /api/contacts`, Contacts view and "Who to call" on each system page |
| Truck tablets (P1) | acceptance runs at 390 and 360 px only | Task 1: a 1180×820 project |
| 5. Crew vocabulary and site (P1–P3, AI test) | four mishearing aliases | Task 4–5: `prompts/glossary-v1.json` widening Docs search, a "Crew word" line, a Glossary view |
| 3. Capture as a byproduct; 4. answer once, reuse | every capture is a question post | Task 6–7: Record a tip (voice or typing); lead approves; becomes a Docs note through the existing path |
| All five, written down | summary only in HANDOFF | Task 8: `docs/results/needs-trace.md` |

Decisions (Travis may overrule before execution):
- **The glossary widens Docs search only.** Feeding `retrieve.ALIASES` would also change Ask's shortlist and `gates.py:371`, which is Patrick's safety logic and needs a gate replay and both reviewers. Ask's "Browse docs" hand-off already goes through Docs search, so a crew word reaches the right document there.
- **A tip gets the one severity call a post gets** (the submitted text, before the write), the existing exception to "board text never reaches a model payload".
- **Tips are team mode only.** Session mode accepts only scripted lines and the catalog has no tip lines; the button is hidden and the route refuses.
- **Contacts are invented** and phone numbers use only the fictional 555-0100 to 555-0199 range.

## Global Constraints

- Every value in `corpus/` is invented; `corpus/contacts.json` says so in its `note` and the Docs view shows the synthetic label.
- Board text, contacts and glossary text never reach Ask, the Ask shortlist, the gates or a model payload (CLAUDE.md "Board text never reaches Ask or a model payload").
- `retrieve.ALIASES`, `retrieve.terms`, `gates.py` and `prompts/gates-v1.txt` do not change.
- Session mode accepts only scripted lines (`app/catalog.py`); nothing in this plan adds free text to session mode.
- Copy has no em dashes. Red (`is-danger`) is for an outage only.
- Tests first; `uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t .` and `pnpm --dir web test && pnpm --dir web check` pass before each commit; `pnpm --dir web build && pnpm --dir web e2e` passes at the end of Tasks 1, 3, 5 and 7.
- Never read `.env`, never open `evals/pool.jsonl`, no paid or vendor calls, never push. Commit trailers per the session's attribution lines.
- `app/testing_app.py` stays test-only; its seeded board may gain a tip and a contact sentinel for e2e.

## Review Focus

1. **Ask's identical or related pointer never names a tip.** A tip's text equal to a later Ask question must not turn that NONE into "Open on board" (Task 6 test `test_tips_are_never_an_ask_pointer`).
2. **An empty or no-speech dictation** leaves the tip composer with its text field and the too-loud prompt, never an empty submit (Task 7 test "a no-speech tip dictation keeps the field").
3. **Session mode** never shows Record a tip and the route refuses with `not_in_script` and writes nothing (Task 6 `test_session_refuses_tips`, Task 7 "session mode has no Record a tip").
4. **A contact for "all vehicles"** shows under every vehicle filter; a vehicle-specific one only under its vehicle (Task 2 `test_contacts_filter_by_vehicle_and_system`, Task 3 vehicle-chip test).
5. **A glossary word with punctuation or capitals** ("Juice?") still expands, and a query with no glossary word reports no expansion (Task 4 `test_search_expands_crew_words`).

---

### Task 1: Tablet viewport in acceptance

**Files:**
- Modify: `web/playwright.config.ts` (projects, webServer)
- Modify: `web/e2e/helpers.ts:11-14` (PORTS)

**Interfaces:**
- Produces: Playwright project `"1180x820"` on ports team 5064, session 5065 (5060/5061 stay unused: Chrome blocks SIP ports).

- [ ] **Step 1:** Add `{ name: "1180x820", use: { ...chrome, viewport: { width: 1180, height: 820 } } }` and `server("team", 5064), server("session", 5065)`; add `"1180x820": { team: 5064, session: 5065 }` to PORTS.
- [ ] **Step 2:** Run `pnpm --dir web build && pnpm --dir web e2e`. Expected: every existing test passes in all three projects (the app column is `max-width: 480px` centred, `Shell.svelte:277`). If a geometry or overflow helper assumes a phone width, fix the helper's assumption, not the app, and say so in the commit.
- [ ] **Step 3:** Commit `Needs gaps 1: tablet viewport in acceptance`.

### Task 2: Contacts data and route

**Files:**
- Create: `corpus/contacts.json`, `app/contacts.py`
- Modify: `app/web_models.py` (Contact, ContactsResponse), `app/web.py` (route, load at `launch`/`create_web_app`), `app/testing_app.py` (pass contacts), `packaging/backend.spec` only if `corpus/` is not already bundled whole (it is at line 19: check, do not duplicate)
- Test: `tests/test_contacts.py`, `tests/test_web.py` (route and sentinel)

**Interfaces:**
- Produces: `contacts.load(path: Path | None = None, *, systems: set[str], vehicles: set[str]) -> tuple[Contact, ...]`; `@dataclass(frozen=True) Contact(id: str, name: str, kind: str, phone: str, hours: str, systems: tuple[str, ...], vehicle: str, note: str)` where `vehicle` is a corpus vehicle or `"all vehicles"`; `GET /api/contacts?system=&vehicle=` → `ContactsResponse(contacts: list[Contact], synthetic: Literal[True])`. Wire `Contact` field names match the dataclass.
- `create_web_app` gains a `contacts` argument after `catalog`; update every caller (`launch`, `testing_app`, `WebHarness.make_app`).

`corpus/contacts.json` shape: `{"version": "contacts-v1", "note": "SYNTHETIC. Every name, number and note is invented.", "contacts": [...]}` with 6 entries: kinds `Parts supplier`, `Tow`, `Tool repair`, `Waste hauler`, `Safety line`, `Shop lead`; at least one per system in the systems map and one vehicle-specific (Larch pickup) entry; phones `555-0101` to `555-0106`.

- [ ] **Step 1: Write the failing tests** in `tests/test_contacts.py`:
  - `test_bundled_contacts_load_and_are_synthetic`: loads; 6 contacts; ids unique; every phone matches `^555-01\d\d$`; every system is in the systems map; the file's `note` starts with `SYNTHETIC`.
  - `test_load_refuses_bad_rows`: a real-looking phone (`415-555-2671`), an unknown system, an unknown vehicle, a duplicate id, a missing field: each raises `ValueError`.
  - `test_contacts_are_not_in_the_index`: no chunk id or chunk text in the built index contains any contact name (the loader in `app/db.py` reads `*.md` only; this pins it).
- [ ] **Step 2:** Run `uv run --locked python -m unittest tests.test_contacts -v`. Expected: ImportError.
- [ ] **Step 3:** Implement `app/contacts.py` and the JSON file.
- [ ] **Step 4: Route tests** in `tests/test_web.py` (WebHarness, both modes):
  - `test_contacts_filter_by_vehicle_and_system`: no filter returns all 6; `vehicle=Larch pickup` returns the Larch entry plus every `all vehicles` entry and no Tarn-only entry; `system=Brakes` returns only entries listing Brakes; `synthetic` is true; an unknown vehicle or system is the existing 422 `context()` refusal.
  - `test_contacts_never_reach_ask`: with a contacts file holding the sentinel name `CONTACTSENTINEL Parts`, run an Ask through the route; the sentinel is absent from `self.j.calls`, `self.c.calls` and `self.log_bytes()`.
- [ ] **Step 5:** Run the two test files, then the full Python suite. Expected: OK.
- [ ] **Step 6:** Commit `Needs gaps 2: synthetic contacts and GET /api/contacts`.

### Task 3: Contacts in Docs

**Files:**
- Create: `web/src/docs/ContactsView.svelte`
- Modify: `web/src/lib/types.ts` (Contact, ContactsResponse), `web/src/lib/api.ts` (`contacts(params)`), `web/src/shell.ts` (DocsApi if Docs takes a narrowed API), `web/src/docs/docs.ts` (DocsView gains `{ kind: "contacts" }`), `web/src/docs/Docs.svelte`, `web/src/docs/DocsHome.svelte`, `web/src/docs/SystemList.svelte`
- Test: `web/src/docs/docs.test.ts`; e2e step in `web/e2e/docs.spec.ts`

**Interfaces:**
- Consumes: `GET /api/contacts` (Task 2).
- Produces: `api.contacts(p?: { system?: string; vehicle?: string }): Promise<ContactsResponse>`.

Copy: home tile `Contacts` with sub-line `Who to call · synthetic`; view heading `Contacts`; banner uses the existing `SYNTHETIC_BANNER`; system page block heading `Who to call`; each row shows name, kind, phone as plain text (no `tel:` link), hours, note.

- [ ] **Step 1: Failing vitests** in `docs.test.ts`:
  - "Contacts tile opens the contacts view": shows all fake contacts grouped by kind, the synthetic banner, no `<a href="tel:`.
  - "the vehicle chip filters contacts": with the Larch chip on, `api.contacts` is called with `vehicle: "Larch pickup"`.
  - "a system page lists who to call for that system": SystemList for Brakes calls `api.contacts({ system: "Brakes" })` and renders the block only when the list is non-empty.
- [ ] **Step 2:** `pnpm --dir web exec vitest run src/docs/docs.test.ts`. Expected: FAIL.
- [ ] **Step 3:** Implement. A failed contacts load shows the existing `TooLoud` outage pattern inside the view only; the system page simply omits its block.
- [ ] **Step 4:** Add one e2e step to `docs.spec.ts`: open Docs, tap Contacts, see the synthetic label and a `555-01` number; `expectClean(page)`; screenshot `docs-contacts`.
- [ ] **Step 5:** `pnpm --dir web test && pnpm --dir web check && pnpm --dir web build && pnpm --dir web e2e`. Expected: all pass.
- [ ] **Step 6:** Commit `Needs gaps 3: Contacts in Docs and who to call on system pages`.

### Task 4: Crew glossary for Docs search

**Files:**
- Create: `prompts/glossary-v1.json`, `app/glossary.py`
- Modify: `app/services.py:397-450` (`search`), `app/web_models.py` (`SearchResponse.expanded`, `GlossaryTerm`, `GlossaryResponse`), `app/web.py` (`GET /api/glossary`)
- Test: `tests/test_glossary.py`, `tests/test_web.py`

**Interfaces:**
- Produces: `glossary.load(path: Path | None = None) -> dict[str, tuple[str, ...]]` (term → words it means); `SearchResponse.expanded: list[GlossaryTerm]` with `GlossaryTerm(term: str, means: list[str])`, default `[]`; `GET /api/glossary` → `GlossaryResponse(terms: list[GlossaryTerm], note: str)`.

`prompts/glossary-v1.json`: `{"version": "glossary-v1", "note": "Crew words for Docs search. Invented for the demo shop.", "terms": [{"term": ..., "means": [...]}]}` starting from `juice → fluid`, `antifreeze → coolant`, `tranny → transmission`, `atf → transmission, fluid`, `mask → respirator, n95`, `tires → wheel`. The calibration test below decides the final list: drop any term it rejects.

- [ ] **Step 1: Failing tests** in `tests/test_glossary.py`:
  - `test_terms_are_absent_and_meanings_present` (known-answer anchor on the real corpus): every term appears in no chunk text of the built index, and every `means` word appears in at least one. A term that already appears is useless and fails; a meaning nothing contains is a dead expansion and fails.
  - `test_load_refuses_bad_terms`: multiword term, uppercase term, a term that is a `retrieve.STOPWORDS` word, empty `means`, duplicate term: each `ValueError`.
  - `test_ask_paths_are_untouched`: `retrieve.ALIASES` has no glossary term; `retrieve.terms("brake juice") == ["brake", "juice"]`; `"fluid" not in gates.request("how much brake juice", [], gates.VOCAB).parts` after `glossary.load()` has run.
- [ ] **Step 2:** Run. Expected: ImportError.
- [ ] **Step 3:** Implement the loader; in `services.search`, extend each word's group with `glossary` meanings after aliases, and return `expanded` for every glossary term the query used (in query order, once each).
- [ ] **Step 4: Route tests** in `tests/test_web.py`:
  - `test_search_expands_crew_words`: `q=Juice?` returns at least one `brake-fluid-flush` hit and `expanded == [{"term": "juice", "means": ["fluid"]}]`; the same query with `glossary.load` patched to `{}` returns `nothing_matched: true` (degeneracy check: the expansion is what found it); `q=brake fluid` has `expanded == []`.
  - `test_glossary_route`: returns every term with its note, in both modes.
- [ ] **Step 5:** Full Python suite, including `tests/test_gates.py` unchanged. Expected: OK.
- [ ] **Step 6:** Commit `Needs gaps 4: crew glossary widens Docs search only`.

### Task 5: Glossary in Docs

**Files:**
- Create: `web/src/docs/GlossaryView.svelte`
- Modify: `web/src/lib/types.ts`, `web/src/lib/api.ts` (`glossary()`), `web/src/docs/docs.ts` (DocsView `{ kind: "glossary" }`), `web/src/docs/Docs.svelte`, `web/src/docs/DocsHome.svelte`, `web/src/docs/SearchView.svelte`
- Test: `web/src/docs/docs.test.ts`; e2e step in `web/e2e/docs.spec.ts`

**Interfaces:**
- Consumes: `SearchResponse.expanded`, `GET /api/glossary` (Task 4).

Copy: search line `Crew word: "juice" means fluid` (one line per expanded term, plain text, never a status colour); home tile `Crew glossary` with sub-line `Shop words · <n> terms`; view lists `term → means` rows and the file's note.

- [ ] **Step 1: Failing vitests:** "search shows the crew word it used" (fake response with `expanded`), "no crew-word line when nothing expanded", "Crew glossary tile lists every term".
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** e2e step: from Ask, a NONE answer's Browse docs for a question containing `juice` lands on search with the crew-word line (use or add a testing_app line whose NONE prefill keeps `juice`); `expectClean`.
- [ ] **Step 5:** `pnpm --dir web test && pnpm --dir web check && pnpm --dir web build && pnpm --dir web e2e`.
- [ ] **Step 6:** Commit `Needs gaps 5: crew words shown in Docs search and a glossary view`.

### Task 6: Tips on the board (backend)

**Files:**
- Modify: `app/board.py` (schema `posts.kind`, migration, `create_tip`, `identical`/`related` filter, `_post` dict), `app/web_models.py` (`Post.kind`, `TipRequest`), `app/web.py` (`POST /api/board/tips`), `app/testing_app.py` (seed one tip)
- Test: `tests/test_board.py`, `tests/test_web.py`, `tests/test_pipeline.py` (BoardPointerTests)

**Interfaces:**
- Produces: `SqliteBoardStore.create_tip(author, text, severity, severity_classified, vehicle, job, system, idempotency_key) -> dict` (the post dict, `kind == "tip"`, with `answer_count == 1`); post dicts gain `"kind": "question" | "tip"`; wire `Post.kind: Literal["question", "tip"] = "question"`; `TipRequest(text: str (1..4000), vehicle, job, system, idempotency_key)` mirroring `PostRequest`; `POST /api/board/tips` → `Post`.
- Schema: `kind text not null default 'question'` in `create table posts`; on open, if the column is missing (`pragma table_info(posts)`), `alter table posts add column kind text not null default 'question'`.

- [ ] **Step 1: Failing store tests** in `tests/test_board.py`:
  - `test_tip_is_a_post_with_its_own_answer`: one transaction creates the post (`question == text`, `kind == "tip"`) and one answer by the same author with the same text; `status == "answered"`; a lead's `approve` then `add_note` works exactly as for a question post.
  - `test_tip_idempotency`: the same author and key returns the first tip and writes nothing new.
  - `test_old_board_file_gains_kind`: a board file created with the old schema opens, gains `kind`, and its rows read as `"question"`.
  - `test_tips_are_never_an_ask_pointer`: with a tip whose text equals a question, `identical(...)` and `related(...)` return None.
- [ ] **Step 2:** Run `uv run --locked python -m unittest tests.test_board -v`. Expected: FAIL.
- [ ] **Step 3:** Implement the store changes.
- [ ] **Step 4: Failing route tests** in `tests/test_web.py`:
  - `test_team_tip_route`: posts a tip as JORDAN; severity classified once on the exact text; the response is `kind: "tip"`, `answer_count: 1`; the thread shows the tip's answer authored by JORDAN; a repeated key returns the same post with no second Jev call; a changed text under the same key is 409, as for posts.
  - `test_session_refuses_tips` (SessionTests): 422 `not_in_script`, no Jev call, no row.
  - In `tests/test_pipeline.py` BoardPointerTests: `test_ask_pointer_skips_tips` (an Ask NONE whose text equals a tip's has `board is None`).
- [ ] **Step 5:** Implement the route next to `create_post` (same `employee`, `context`, job/system resolution, `post_for_key` check and severity call); refuse in session mode before any provider setup.
- [ ] **Step 6:** Full Python suite. Expected: OK.
- [ ] **Step 7:** Commit `Needs gaps 6: tips are board posts with the author's own answer`.

### Task 7: Record a tip (front end)

**Files:**
- Modify: `web/src/lib/types.ts` (`Post.kind`, `TipRequest`), `web/src/lib/api.ts` (`createTip`), `web/src/shell.ts` (BoardApi), `web/src/board/board.ts` (`Draft.kind?: "tip"`), `web/src/board/Board.svelte`, `web/src/board/BoardFeed.svelte`, `web/src/board/BoardCard.svelte`, `web/src/board/ConfirmPost.svelte`, `web/src/board/Posted.svelte`, `web/src/board/ThreadView.svelte`
- Test: `web/src/board/board.test.ts`; e2e in `web/e2e/board.spec.ts`

**Interfaces:**
- Consumes: `POST /api/board/tips`, `Post.kind` (Task 6).
- Produces: `api.createTip(body: TipRequest): Promise<Post>`.

ConfirmPost renders the tip variant when `draft.kind === "tip"`: it keeps its mic, tags, `onCommitted`, late-result and hidden-page guards, and calls `createTip` instead of `createPost`. Copy: feed button `Record a tip` (team mode only, signed in); composer heading `Record a tip`, helper `Say what you'd tell a new hire. A lead checks it before it goes in the docs.`, field label `Tip`, submit `Save tip`; feed and thread tag `Tip`; Posted line `Tip saved · a lead checks it before it goes in the docs`. The Board badge never counts the author's own tip answer.

- [ ] **Step 1: Failing vitests** in `board.test.ts`:
  - "Record a tip opens the composer and saves a typed tip": `createTip` receives the text, the chosen vehicle and job and a fresh key; the Posted screen shows the tip line.
  - "a dictated tip lands in the field": fake transcription fills the field; nothing is sent until Save tip.
  - "a no-speech tip dictation keeps the field": the too-loud prompt shows, the field is unchanged, Save tip stays disabled when empty.
  - "a tip shows the Tip tag in the feed and thread, and a lead can approve it" (existing approve flow).
  - "session mode has no Record a tip".
  - "the author's own tip answer does not light the Board badge".
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** e2e in `board.spec.ts`, team mode: sign in, Record a tip, type, Save tip, see it in the feed with the Tip tag; sign in as the lead, approve, add the note to its document, open Docs and see the note block; `expectClean`; screenshot `board-tip`.
- [ ] **Step 5:** `pnpm --dir web test && pnpm --dir web check && pnpm --dir web build && pnpm --dir web e2e`.
- [ ] **Step 6:** Commit `Needs gaps 7: Record a tip on Board`.

### Task 8: Needs trace of record and docs

**Files:**
- Create: `docs/results/needs-trace.md`
- Modify: `docs/web-app.md` (routes `/api/contacts`, `/api/glossary`, `/api/board/tips`, `Post.kind`, `SearchResponse.expanded`; the `/api/script` variants from Codex P1 #11), `docs/superpowers/specs/2026-11-09-shoptalk-web-app-design.md` (Known deviations: tips, contacts, glossary scope)

- [ ] **Step 1:** Write `needs-trace.md`: one row per Proj 03 need and per observed condition (P1–P3, P4, P5), each with status (met, partly met, not met), the screen or file that meets it, and the evidence (test name or e2e screenshot). State its limits at the top: design-level, one author wrote the corpus and the trace, not user-tested. List what stays future work: photo input, wake word or ring, condition tags (tide), serving approved answers in Ask (key decision), reaching the server from a jobsite (it binds `127.0.0.1`).
- [ ] **Step 2:** Update the two docs. Grep the new copy and docs for an em dash: `grep -n "—" docs/results/needs-trace.md web/src/docs/*.svelte web/src/board/*.svelte` returns nothing new.
- [ ] **Step 3:** Commit `Needs gaps 8: needs trace of record and route docs`.
