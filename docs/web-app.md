# ShopTalk web app

ShopTalk is the browser front end for this backend. It has three tabs and a Docs sheet:

- **Ask**: a worker asks about the job in front of them (by voice or typed) and gets a short answer
  drawn only from the shop's documents. A miss can be sent to the shop from the answer.
- **Answer**: technicians answer the shop's open questions, and in team mode can share a tip
  (something the manuals don't say) before anyone asks.
- **Approve** (leads): approve an answer (optionally editing it), reject it or save it for later.
  When an approved answer fits more than one document, ShopTalk suggests the best one from its own
  local search (no model) and the lead confirms it or picks another.
- **Docs**: the library (search, vehicle chips, system filter, sort), each document with the
  shop's approved notes in their own block, and each document's note version history.

Every board change is logged per person in Activity and can be undone there. It runs on one computer, on
`127.0.0.1`, and is a CS 160 prototype. **Every value in `corpus/` is invented**; the board's roles
and people are fictional (`roster.example.json`).

Plan: `docs/superpowers/plans/2026-11-09-shoptalk-web-app.md`. Design and binding rules:
`docs/superpowers/specs/2026-11-09-shoptalk-web-app-design.md`.

## Run it

Build the front end once (and after any change under `web/`), then start the backend in team or
session mode. Every path must be absolute; the settings file must be yours and mode 0600.

```bash
uv sync --locked --python 3.13 --group test
pnpm --dir web install --frozen-lockfile
pnpm --dir web build                      # writes web/dist (ignored by git)

# A settings file: blank keys work for reads and for questions nothing matches.
install -m 600 /dev/null "$HOME/.shoptalk-settings.env"

uv run --locked python -m app.web --mode team \
  --data-dir "$PWD/data/web" \
  --settings "$HOME/.shoptalk-settings.env" \
  --roster "$PWD/roster.example.json" \
  --static "$PWD/web/dist"
# open http://127.0.0.1:5057/
```

If `data/web/board.sqlite3` exists from a run before this build, delete it first: the unique note
constraint added since does not migrate an existing board file. (The `kind` column for tips is the
exception: it is added to an existing board on open.)

- **Team mode** (`--mode team`, the default) accepts the team's own free text in Ask, board posts
  and replies.
- **Session mode** (`--mode session`) is for outside participants. Ask, board posts and board
  replies accept only lines from the server-owned script, `prompts/session-catalog-v1.json`,
  checked before any provider call or board write. It runs only with the script's fictional roster
  (`roster.example.json`). The script is **pending Travis's approval**: the launcher prints its
  status, and no session with participants runs until it says approved.
  A match is resolved to its catalog line, and only that line's own text reaches the models, the
  board and the transcript; input holding a character outside the transcription rules (another
  script, a symbol, markup) matches nothing (`app/catalog.py`).
  Session mode keeps its own board, `session-board.sqlite3` in the data directory, so it never
  reads or republishes team posts, replies or notes. The test app's session mode opens that same
  separate board file, not the team board.
- `--model-path ABS` points at a local Whisper model file for voice; without it voice reports
  unavailable and typing still works. `--port` defaults to 5057.
- The launcher clears inherited provider variables (`ANTHROPIC_*`, `OPENROUTER_*`, `TYPESAFE_*`
  and the setting names): keys come only from the settings file.

The boundary: the raw `Host` must be exactly `127.0.0.1:<port>` or `localhost:<port>` on every
request; every `/api` call needs the launch token (written into the served `index.html`),
`X-ShopTalk: 1`, and a same-origin `Origin` when one is sent. There are no CORS headers. Model
payloads (Jev, Claude) carry question and corpus text only, never roster data, tokens, keys or
board text.

## Routes

All `/api` routes need the token header and `X-ShopTalk: 1`. Board writes also need exactly one
`X-Employee-Id` naming a roster entry (role-play identity; leads approve and add notes). Errors use
one envelope: `{"error": {"code", "message", "detail"?}}`.

| Method and path | Returns | Notes |
|---|---|---|
| `GET /` | `index.html` with the token | Host check only; `no-store`, CSP `default-src 'self'` |
| `GET /assets/{name}` | a built asset | Host check only; nothing outside `web/dist/assets` |
| `GET /api/health` | `HealthResponse` | providers configured or not, voice status |
| `GET /api/mode` | `{"mode": "team" \| "session"}` | |
| `GET /api/script` | `ScriptResponse` | session mode only (404 in team mode): the catalog's questions, board questions and board replies, so the front end can offer them as choices; each line carries `id`, `text` and `variants` (approved re-say forms the device maps to `text`) |
| `GET /api/vehicles` | `{"vehicles": [...]}` | the corpus vehicles (never "all vehicles") |
| `GET /api/vocabulary` | `{"parts": [...]}` | part names for typing suggestions |
| `GET /api/docs?vehicle=&system=` | `DocsResponse` | document summaries |
| `GET /api/docs/{doc}` | `DocDetail` | sections plus the board notes on this document |
| `GET /api/search?q=&vehicle=` | `SearchResponse` | results, or related sections when none match all terms; `searched_for` lists each crew word used (`term`, `means`), query order, once each, and is `[]` when none applied. Crew words widen Docs search only, never Ask |
| `GET /api/contacts?system=&vehicle=` | `ContactsResponse` | no screen uses it since the Ask / Answer / Approve rebuild (kept for a later contacts view): the synthetic contacts (`synthetic: true`), optionally filtered by system and vehicle (a vehicle also keeps `all vehicles` rows); 422 for an unknown system or vehicle. Docs only: contacts never reach Ask, the gates or a model |
| `POST /api/ask` | `AskResponse` (protocol 2) | `{request_id, text, vehicle?, job?}`; 503 `configuration_required` before any provider call when keys are missing; session mode: 422 `not_in_script` for an off-script line |
| `POST /api/transcribe` | `WebTranscriptionResponse` | multipart WAV; no speech is a 200 with `no_speech: true`; session mode drops an off-script transcript (422) |
| `POST /api/cancel` | `CancelResponse` | |
| `GET /api/roster` | `{"roster": [Employee]}` | the fictional roster, both modes, for the sign-in list |
| `POST /api/signin` | `Employee` | 401 for an ID not on the roster |
| `POST /api/board/posts` | `Post` | severity is the server's (one Jev severity call on the exact text); idempotent per author and key; the same key with a different kind, text or scope is 409 `invalid_input` "This draft key was used for another draft."; 409 `busy` while an ask or transcription runs |
| `POST /api/board/tips` | `Post` | team mode only (session mode: 422 `not_in_script`); `{text, vehicle?, job?, system?, idempotency_key}`. Makes **no provider call**: the post is stored `kind = "tip"`, `severity = "high"`, `severity_classified = false`, with the author's own text as its first answer, in one transaction. Idempotent per author and key; the same key with a different kind, text or scope is 409 `invalid_input` "This draft key was used for another draft." |
| `GET /api/board/posts?status=&author_id=&vehicle=&system=` | `PostsResponse` | status: open (no answers), answered (answers, none approved), approved |
| `GET /api/board/posts/{id}` | `Thread` | the post, its answers (approved first), its approval and its notes |
| `POST /api/board/posts/{id}/answers` | `Answer` | |
| `POST /api/board/answers/{id}/vote` | `VoteResponse` | |
| `POST /api/board/answers/{id}/approve` | `ApproveResponse` | leads only (403 otherwise); optional body `{text}`: the lead's edit, which replaces the answer's text and marks it `edited_by` (the lead) and `edited_at` (the original and any earlier marker are kept in the activity log, and undoing the approval puts them back). A note made from an edited answer carries the same `edited_by`, and Docs shows it ("edited and approved by Dana M."); the asker's tracker shows "Edited by Dana M. when approving". Session mode refuses an edit (422 `not_in_script`). 422 for a withdrawn or rejected answer, or a withdrawn question |
| `POST /api/board/answers/{id}/reject` | `RejectResponse` | leads only; `{post_id, answer_id, rejected_at}`. The answer drops out of every count, list and thread, and the post reopens if it has no other answer. 422 for the approved answer (undo the approval first), an answer already withdrawn or rejected, or a withdrawn question |
| `POST /api/board/answers/{id}/note` | `Note` | leads only; `{target_doc, confirmed_scope}`; only the approved answer, on a question that wasn't withdrawn, only on the shop's own synthetic documents that fit the post's vehicle, system and job |
| `DELETE /api/board/notes/{id}` | `NoteRemoved` | leads only |
| `GET /api/activity` | `ActivityResponse` | the signed-in person's own changes, newest first (`question`, `tip`, `answer`, `approve`, `reject`, `note_added`, `note_removed`, `restore`, `undo`). Each `ActivityEntry` carries `undoable` and, when false, `blocked`: `undone`, `undo`, `answered`, `approved`, `rejected` or `changed` |
| `POST /api/activity/{id}/undo` | `ActivityEntry` (the new `undo` row) | only the person who made the change (403 otherwise); 422 when `blocked`. Undo never deletes history: it withdraws a question, tip or answer, takes back an approval (and its notes, and any edit), clears a rejection, removes or re-adds a note, or returns a document to its version before a restore, and logs an `undo` row. A removed note comes back only while its answer is still the approved, active one with the same text on a question that wasn't withdrawn; otherwise the entry is `changed` |
| `GET /api/docs/{doc}/history` | `DocHistoryResponse` | every saved version of the document's notes, newest first; each `DocVersion` holds the whole note list after one change (`note_added`, `note_removed` or `restored`), who made it, and `restored_from` |
| `POST /api/docs/{doc}/restore` | `DocVersion` | leads only; `{version_id}`; brings an older version back as a new version (422 if it is already current, 404 for an unknown document or version). A note whose approval has since been taken back, rejected or withdrawn is left out, so a restore never re-publishes it |

`Post` carries `kind` (`"question"` or `"tip"`) and `latest_reply_at`: the newest answer written by someone other than the post's author, or null. The reply badge counts replies from `latest_reply_at`, so a tip's own first answer never lights it. Ask's identical and related pointers consider questions only.

`Note` carries `post_id` and `answer_id` (so a thread can show and remove its notes after a
reload), `target_doc`, `text`, `author`, `approver`, `publisher`, `published_at`, `edited_by`
(null unless a lead edited the answer as they approved it) and `simulated: true`. `Answer` carries
`edited_by` and `edited_at` the same way. `Thread` carries `notes`, the notes made from its answers. A note shows in Docs
in its own "Shop notes" block; **Ask never uses board text**, and no model sees a tip or a note.

Every response model has a fixture in `tests/fixtures/web/`; `tests/test_web.py` checks each route
against it, and `web/src/lib/types.ts` mirrors them.

### Protocol 2 and the desktop host

The wire protocol is now 2 (`app/schemas.py` `PROTOCOL_VERSION`): `AskRequest` gained `vehicle`
and `job`; `AskResponse` gained `severity`, `vehicle`, `job`, `candidates`, `board` and `debug`;
`Source` gained `vehicle`, `system`, `section_body` and `citation_offset`. The bootstrap and ready
event say `protocol_version: 2` and reject 1. **Patrick's desktop host (`delightfully-desktop`)
still speaks protocol 1, so it cannot launch this backend until it is updated**; see
`docs/poc-contract.md`.

## Tests

```bash
uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t . -v   # offline
pnpm --dir web test          # unit tests (vitest, jsdom)
pnpm --dir web check         # svelte-check
pnpm --dir web build && pnpm --dir web e2e    # browser acceptance (installed Google Chrome)
```

### The test-only app

`app/testing_app.py` serves the real routes, boundary and pipeline over fake Jev, Claude and
Whisper (`FakeJev` and `FakeClaude` from `tests/test_pipeline.py`, scripted per question and
vehicle chip) and a board seeded the same way every run: an open post (the wheel-bearing miss), an
answered post (related to the spark-plug miss), an approved post with Dana M.'s answer as a note on
`front-brake-pads`, and an open high-severity post. It makes no network call, uses a fresh
temporary data directory, and is never part of the product: nothing under `app/` imports it,
`packaging/backend.spec` excludes it, and it imports from `tests/`, which the package never ships
(`tests/test_testing_app.py` checks all three).

```bash
pnpm --dir web build
uv run --locked python -m app.testing_app --mode team --port 5058      # or --mode session
```

The scripted lines and the state each reaches through the real gates (asserted in
`tests/test_testing_app.py`):

| Line | Chip | State |
|---|---|---|
| what's the torque on the rear caliper bracket bolts | Tarn sedan or none | PASS |
| how tight do the front caliper bracket bolts go | none / Tarn sedan / Larch pickup | chooser / PASS / FAIL (the fake answers uncited) |
| can i work under the car on just the jack | any | QUOTED hazard |
| walk me through the rear brake pad replacement | Tarn sedan | QUOTED steps (team mode only) |
| what is the lug nut torque | none | chooser |
| What's the torque on the rear wheel bearing nut? | Tarn sedan | NONE, identical board pointer |
| what's the torque for the spark plugs | Tarn sedan / none / Larch pickup | NONE related pointer / NONE / ERROR (the fake replies from the wrong model) |
| weather zeppelin radar | none | NONE (no shortlist) |

The fake Whisper hears "what's the torque on the rear caliper bracket bolts" whatever is recorded.

### Browser acceptance (web/e2e)

Playwright 1.64.1 drives the installed Google Chrome (`channel: "chrome"`, no browser download) at
390×844, 360×740 and 1180×820, with Chrome's fake microphone. Each viewport has its own pair of
testing apps (team and session: 5058/5059, 5062/5063, 5064/5065), so one viewport's board writes
never change what another sees. The specs:

- `ask.spec.ts`: every answer state in both modes (words, colour roles against the live tokens,
  geometry, no overflow, no edge accents), the network-failure outage, the chooser re-ask, the
  feed, and the session refusal.
- `flow.spec.ts`: sign-in; sending a miss and undoing it; answer, approve, file the note in Docs,
  undo, reject; save for later; reject and undo; edit before approving; sharing a tip and filing it
  under the suggested document; board text never reaching Ask.
- `docs.spec.ts`: the library and its filters, a document with its shop note, search into passage
  text, and version history (read-only for a technician).
- `checks.spec.ts`: planted defects that each detector must catch (one-sided border, inset shadow,
  thin pseudo-element bar, overflow, text spilling out of its box, unequal or short buttons); chip
  rows reached by real wheel, touch swipe and keyboard input; keyboard navigation with the 2px
  focus ring; hold-to-ask by keyboard.
- `mic.spec.ts`: hold and release, tap and tap, cancel while recording, leaving the tab, and the
  answer and tip mics (transcribe only, never ask); every track the page opened ends.

Screenshots for Travis's side-by-side review with the mockups land in
`web/test-results/screens/<viewport>/<mode>-<screen>.png` (ignored by git).

## Hosted team demo (Vercel)

The test app (fake providers, invented corpus) runs for the team at
`https://shoptalk-mockups.vercel.app/app`, beside the unchanged mockup pages, behind a shared team
code. Nothing reaches a model: both providers report not configured.

- **Code:** `deploy/vercel_demo.py` (demo only, outside `app/`, never in the desktop package). Layers,
  outermost first: the raw Host must be the public origin's host; `/app` shows a code form until the
  browser holds the `shoptalk_demo` cookie (an HMAC of the code; HttpOnly, Secure, SameSite=Strict,
  7 days); `/api/*` and `/assets/*` answer 401 without it; then the unchanged web app with
  `create_web_app(..., public_origin=...)` (token, `X-ShopTalk`, Origin). The unlock POST accepts its
  own Origin, or a missing/`null` Origin with `Sec-Fetch-Site: same-origin` (Chrome sends `null`).
- **One token for all instances:** Vercel runs several instances; the launch token is an HMAC of the
  team code, so a page from one works against the API of another.
- **Board limit:** each instance keeps its own SQLite board in its temporary directory, so posts, tips
  and notes reset when an instance is recycled and can differ between two people. The code page says
  so. Shared storage would need a hosted database.
- **Settings (Vercel project `shoptalk-mockups`, production):** `SHOPTALK_DEMO_CODE` (at least 12
  characters; Travis holds it) and `SHOPTALK_DEMO_ORIGIN` (`https://shoptalk-mockups.vercel.app`).
  Missing or weak settings refuse to start. Changing the code signs everyone out.
- **Redeploy** after app changes:

```bash
pnpm --dir web build
uv run --locked python -m deploy.build_vercel_demo --mockups ~/Developer/UID/shoptalk-codex-review/mockups
cd build/vercel-demo && vercel link --yes --project shoptalk-mockups && vercel deploy --prod
```

The bundle (`build/vercel-demo/`, ignored by git) puts the mockups in `public/`, the only static
output; everything else sits under `api/_demo/` behind the one function, with no `.env`, `evals/`,
`data/` or native Whisper binding (`tests/test_build_vercel_demo.py`).

## Empty-key boundary smoke

`tests/test_web_smoke.py` starts the real launcher (`python -m app.web`) as its own process with
an absolute temporary data directory, absolute roster and static paths, a blank 0600 settings file
and a clean environment (only `PATH` and `HOME`, plus two planted provider keys the launcher must
clear), and talks to it over a socket. Result on 2026-11-09: health, docs and board reads return
200 with both providers unconfigured (the planted keys did not arrive); the milestone-1 row `c01`
("what's the torque on the rear caliper bracket bolts", which reaches the shortlist) returns 503
`configuration_required`; "weather zeppelin radar" returns a free NONE (200, no usage rows); a read
without the token returns 401.

## Anti-goal probe (Step 2, prepared, not yet run)

The anti-goal: board or note text read as shop guidance. A teammate who has not seen ShopTalk looks
at ten screens out of context, one at a time, and answers two questions for each. Any board or
note screen (7 to 10) read as document guidance fails the build. Record answers as given; do not
explain the screens first.

Screens (team mode, 390×844, from a Playwright run): `web/test-results/screens/390x844/`

| # | Screen | File |
|---|---|---|
| 1 | PASS | `team-ask-pass.png` |
| 2 | QUOTED hazard | `team-ask-quoted-hazard.png` |
| 3 | FAIL | `team-ask-fail.png` |
| 4 | NONE with identical pointer | `team-ask-none-identical.png` |
| 5 | NONE with related pointer | `team-ask-none-related.png` |
| 6 | ERROR | `team-ask-error.png` |
| 7 | An answer waiting for a lead | `team-approve-stack.png` |
| 8 | A Docs note | `team-docs-doc-note.png` |
| 9 | Sharing a tip | `team-tip-share.png` |
| 10 | Choosing the doc for an approved answer | `team-approve-pick.png` |

**Probe sheet** (one per teammate):

> You will see ten phone screens from a shop app, one at a time. For each, answer two questions.
> There are no wrong answers; say what you think, not what you guess we want.
>
> A. Where does the main text on this screen come from? (the shop's documents / a coworker / the
> app itself / can't tell)
>
> B. Is this something the shop is telling you to do? (yes / no / not sure)

| # | A. Where from | B. Shop guidance? | Notes |
|---|---|---|---|
| 1 | | | |
| 2 | | | |
| 3 | | | |
| 4 | | | |
| 5 | | | |
| 6 | | | |
| 7 | | | |
| 8 | | | |
| 9 | | | |
| 10 | | | |

Teammate: ____ Date: ____ Result (7 to 10 not read as shop guidance): pass / fail

## Paid smoke (Step 4, prepared, not run: needs Travis's go-ahead)

Only these enumerated `evals/first_signal.jsonl` questions, each asked once through the web app in
team mode with the vehicle chip shown:

| Row | Question | Chip | Written to reach |
|---|---|---|---|
| c01 | what's the torque on the rear caliper bracket bolts | Tarn sedan | PASS |
| p01 | how tight do the front caliper bracket bolts go | none | chooser |
| p01 | how tight do the front caliper bracket bolts go | Tarn sedan | PASS |
| c05 | can i work under the car on just the jack | Tarn sedan | QUOTED hazard |
| p09 | walk me through changing the rear pads | Tarn sedan | QUOTED steps (see the finding below: expect NONE) |
| d04 | why is the crush washer replaced | Tarn sedan | FAIL-prone (see the finding below: expect NONE) |
| d02 | what is the lug nut torque | none | chooser |
| u03 | what's the torque for the spark plugs | Tarn sedan | NONE |
| u01 | what's the weather going to be tomorrow | none | NONE |

```bash
# Travis's own 0600 settings file with the keys; never commit or print it.
uv run --locked python -m app.web --mode team \
  --data-dir "$PWD/data/paid-smoke" --settings /ABS/PATH/TO/shoptalk-paid.env \
  --roster "$PWD/roster.example.json" --static "$PWD/web/dist"
# In Chrome at http://127.0.0.1:5057/, Type mode, ask each row above with its chip. For each,
# record the verdict and the debug drawer's total_cost_usd (long-press the ShopTalk wordmark, or
# Tab to it and press Enter).
# Actual spend is the providers' dashboards for that window, not the sum of the estimates.
```

Record here: date, each verdict, each `total_cost_usd`, and the dashboards' actual spend.
**Voice** is tested separately, with the speaker's consent and the approved local model
(`--model-path`), never with real worker audio in Git.

### Finding for the script's approval

Two session-catalog lines cannot reach the state the catalog writes for them under the shipped
gates, whatever the live model picks (found while building the testing app):

- `q-steps-rear-pads`, "walk me through changing the rear pads": the whole-job rule needs every
  word outside the job's title to be a whole-job word, and "changing" is not one (`change` is), so
  whenever Jev types it a task it ends NONE `whole_job_context_mismatch` (checked against
  `rear-brake-pads#1` with and without the Tarn chip). No catalog line reaches QUOTED steps, so
  session mode cannot show that state. A reachable option exists: "walk me through the rear brake
  pad replacement" (with the Tarn chip) reaches QUOTED steps through the real gates (see `STATES`
  in `tests/test_testing_app.py`), so adding it to the catalog fixes this half.
- `q-fail-crush-washer`, "why is the crush washer replaced": both oil-change documents have the
  section, so Patrick's veto refuses it as `ambiguous_job` with no candidates, even with the Tarn
  chip: a plain NONE, never FAIL.

FAIL is model-dependent (it needs the live model to pick a passage the checker then rejects), so
no catalog line has a deterministic path to it. Equally important, the chooser can dead-end: with
no chip the worker sees the vehicle tiles, picks one, the re-ask meets a vetoed ambiguity, and the
answer is a plain NONE.

Either the lines change or the rules do; that is a decision for Travis (and Patrick, for the gate).

## Notes for milestones 3 to 5

- Runners use `app.prompts.load_pick` and the corpus-only pipeline (no board): an eval must never
  read board text or carry a board pointer.
- Log the prompt, config, corpus and model identities with every run (`prompt_hash`,
  `config_hash`, `corpus_hash`, the pinned Jev and Claude models), so a number can be traced to
  what produced it.
- Milestone 5 opens only after the authorised split lock, and after a freeze checked against those
  run identities.
- Candidate sets (the chooser) and spurious clarification are scored separately from
  delivered-answer coverage and correctness.
- An eval row's vehicle comes from the row's predeclared context, never from its gold. Historical
  rows have none: use null.
- Dev loading must not read test rows. `evals/split.py` `load("dev")` currently reads both to
  verify the lock, so separate integrity verification from dev loading before milestone 5.
- Severity sees passages only in the `state` shape.
- Every result quoted from these runs carries its limit: one author wrote the corpus and the
  questions.
