# Needs trace: what the build meets of Project 03

Date: 2026-11-10. Branch `web-app`, through commit `2b36ba7`. Source: the team's Project 03 final draft (participants P1 to P5, the observed conditions per site, the Top 5 Needs).

## Limits

- **Offline and design-level.** Everything below was checked by unit tests and browser runs over fake providers (fake Jev, Claude and Whisper) at 390x844, 360x740 and 1180x820. No live model, no worksite audio, no wet or gloved hands, no truck-mounted tablet.
- **One author wrote the corpus, the trace and the tests.** Every value in `corpus/`, the contacts and the crew words is invented. A test passing shows the build does what its author intended, not that the intent fits a crew.
- **No participant has used it.** "Met" means the behavior exists and a test or screenshot shows it. It never means a worker was helped.
- **Need 3 stays open.** Record a tip is in-context manual capture: a worker opens a job page or the Board and writes a tip. That is a new writing task, not capture as a byproduct of work.

Status words: *met* (behavior built and checked in the prototype), *partly met* (a piece is built; the named gap remains), *open* (not built).

## The Top 5 Needs

| Need (participants) | Status | Where in the build | Evidence | Gap |
|---|---|---|---|---|
| 1. Ask and record in whatever way the moment allows (P1 to P5) | partly met | Ask: Voice/Type switch, hold or tap to talk, "It's loud in here" prompt with "Type it instead" (`web/src/ask/`); a tip or board post also takes dictation or typing (`web/src/board/ConfirmPost.svelte`); Whisper runs locally | `AskScreen.test.ts`: "no_speech and an empty successful transcript show TooLoud with zero ask calls", "a short tap latches; the next tap sends", "switching to Type while recording cancels the recording"; `mic.spec.ts` (hold, tap, cancel, leaving the tab, board composer mic); `board.test.ts`: "a dictated tip lands in the field and nothing is sent until Save tip", "a no-speech tip dictation keeps a non-empty field and shows the too-loud prompt" | Voice and typing only; no photo, wake word or ring. Fake Whisper, so no evidence on loud or wet audio. |
| 2. Know who to contact, not just how to do the task (P1) | partly met | Docs: Contacts row opens a directory grouped by kind, labelled `Synthetic contacts`; "Who to call" on a system page; `corpus/contacts.json`, `app/contacts.py`, `GET /api/contacts` | `tests/test_contacts.py`: `test_bundled_contacts_load_and_are_synthetic`, `test_load_refuses_bad_rows`, `test_contacts_are_not_in_the_index`; `tests/test_web.py`: `test_contacts_filter_by_vehicle_and_system`, `test_contacts_never_reach_ask`; `docs.test.ts` "contacts" describe; e2e `docs.spec.ts` "contacts: the directory and who to call on a system page", screens `docs-contacts` and `docs-system-contacts` | Lookup only, 7 invented rows. No contractor management, hand-off or upkeep of relationships; no tel: link; contacts are Docs-only and never reach Ask. |
| 3. Capture knowledge as a byproduct of work (P1, P4, P5) | **open** | Closest piece: Record a tip, from a job outline (`Record a tip for this job`) or the Board (`Record a tip`), team mode only; the board approval flow and Docs notes it feeds were built earlier | `board.spec.ts` "record a tip from a job's page, a lead approves it, and it shows as a note in Docs" (screens `board-tip-confirm`, `board-tip-saved`, `board-thread-tip`, `docs-outline-tip-note`); `tests/test_board.py` `TipTests` | A tip is a deliberate entry on a separate screen. Nothing pulls knowledge from a briefing, a work order or a job wrap-up. Needs a capture point inside an existing routine, observed with users. |
| 4. Spend less of the expert's time repeating answers (P1, P3, P4) | partly met | Board: a question goes to the board, a lead approves one answer, a lead adds it to the job's Docs page as a note; Ask shows an identical or related board pointer on a NONE; tips enter the same path | `board.spec.ts` "answer a question, and a lead approves it", "post from a NONE, then the post is found identical"; the tip e2e above (a lead approves a tip and adds the note); `tests/test_web.py` `test_tip_note_stays_out_of_ask_and_search`; `tests/test_board.py` `test_tips_are_never_an_ask_pointer` | An approved answer is readable in Docs but Ask never reuses it, by design (board text never reaches Ask or a model). The answer is repeated by reading, not by asking. A recorded key decision would be needed to change that. |
| 5. Answers that fit this crew's vocabulary and site (P1 to P3, plus the AI test) | partly met | Crew words widen Docs search only (`prompts/glossary-v1.json`, `app/glossary.py`, `RealServices.search`); search shows `Searched for` lines from `SearchResponse.searched_for`; vehicle chip and job scope on Ask, Docs and the board | `tests/test_glossary.py`: `test_terms_are_absent_and_meanings_present`, `test_load_refuses_bad_terms`, `test_ask_paths_are_untouched`; `tests/test_web.py`: `test_search_expands_crew_words`, `test_crew_word_ranks_the_intended_job`; `docs.test.ts` "search says what a crew word was searched as"; e2e `docs.spec.ts` "search says what a crew word was searched as", screen `docs-search-crew-word` | Six invented words (not the team's own, such as "pig"), Docs search only. Ask grounding is unchanged. No site or condition records (tide, panel, valve order). |

## Observed conditions

| Condition (participants) | Status | Where in the build | Evidence | Gap |
|---|---|---|---|---|
| Hands full and often wet; phone carried; wearables risky in water (P1 to P3) | partly met | Phone-sized layout, hold or tap to talk, 46px paired buttons; no wearable dependency | `PushToTalk.test.ts`, `mic.spec.ts`; button geometry checks in every e2e screen | Still needs a screen opened and confirmed. No wet or hands-occupied trial: design-level, untested. |
| Loud generator, compressor and pump (P1 to P3) | partly met | Type mode and the "It's loud in here" prompt; Ask never switches modes on its own | `AskScreen.test.ts` "no_speech and an empty successful transcript show TooLoud with zero ask calls"; `board.test.ts` tip no-speech test | A fake no-speech result says nothing about real worksite audio. |
| Active roadway with traffic control (P1 to P3) | open | None | design-level, untested | No task covers use under traffic-control demands. |
| Timing set by the tide (P1 to P3) | open | None; vehicle and system are context, not conditions | design-level, untested | Site and condition records are deferred. |
| Crew split across sites (P1 to P3) | open | The board is shared only on the one local server; it binds `127.0.0.1` | design-level, untested | Cross-site access is deferred (design spec, localhost bind). |
| Tablets arriving in trucks (P1) | partly met | A 1180x820 Playwright project runs every spec against the same centered phone column (the column caps at 480px) | `web/playwright.config.ts` project `1180x820`; the e2e suite at that size (225 passed at `2b36ba7`) | Layout only. Not the mounted device, reach or readability in a cab. |
| Quiet pumps, mostly free hands, gloves at the resin printer, laptop nearby, phone while walking (P4) | partly met | Typed Ask and Docs search on a laptop browser; voice for the walking case; Docs outline and search for "time spent looking" | `AskScreen.test.ts` "type mode shows up to four vocabulary chips, narrowed by the word being typed"; e2e `docs.spec.ts` "search finds passages" | Docs here are the shop's invented documents, not a startup's notes. No gloved or walking use. |
| Constant interruptions, noise, hands busy, seconds between tasks (P5) | partly met | Session history (`HistoryList`), unseen-answer badge on the Board tab, a typed tip kept across a tab change (`TipKeeper` in `web/src/Shell.svelte`); refuse rather than guess: a NONE says "ShopTalk won't guess" and offers Post to board | `history.test.ts` "history_reopens_answer: a row's Open answer shows the stored answer and scope, with no new Ask"; `board.test.ts` "a typed tip survives a tab change and returns; Cancel and Switch person clear it", "the badge ignores a lone self-answer and lights for a later peer reply"; e2e `ask.spec.ts` "history keeps each answer", screen `ask-none` | Resuming after an interruption is tested only for a tip draft, not for an Ask question typed halfway. Seconds-between-tasks use is untested with people. |

## Features the rows above rely on (built before this plan)

Refusing rather than guessing is the check that answers the AI test's failure on crew-only facts: Ask says NONE ("Not in your shop's documents") when no checked passage supports an answer, quotes hazards word for word, and never shows a number it did not check (`tests/test_testing_app.py` `test_every_scripted_state_through_the_real_routes`; e2e `ask.spec.ts` states `pass`, `quoted-hazard`, `fail`, `none`). The board, lead approval and Docs notes carry Needs 3 and 4 as far as they go. The vehicle chip scopes Need 5. None of this has run against a live model in this trace; the paid smoke is not run (see `docs/web-app.md`).

## Future work

- A capture point inside an existing routine (job wrap-up) so a tip is a byproduct, not a separate entry; observe it with users.
- Photo input.
- Wake word or ring.
- Site and condition records (tide, panel, valve order) so answers come back grounded in local facts.
- Ask reuse of approved answers. This is a recorded key decision: today board text never reaches Ask, the shortlist, the gates or a model payload.
- Cross-site access. The server binds `127.0.0.1`; a crew split across sites needs another design.
- Operation under traffic control.
- Tip severity classification. Tips are stored high and unclassified (`severity_classified` false) with no provider call; classifying them would send board text to a model, which needs a separate data-use decision.
