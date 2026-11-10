# ShopTalk web app: design

_2026-11-09. Branch `web-app` (from Patrick's `uv-fastapi`, with `milestone-2` merged in). Mockups: `.superpowers/brainstorm/64133-1794248270/content/` (git-ignored; `workbench-states-v6.html` and `board-and-docs-v3.html` are the approved versions)._

## Why

Voice Q&A won the team's idea selection; the product is *ShopTalk*. A worker with busy hands asks a question about the job in front of them and gets a short answer drawn only from the shop's own documents. When the documents don't cover it, the question goes to a shop-wide board where coworkers answer and a lead can promote an answer into the documents.

The team needs a hi-fi prototype as soon as possible, well before the 2026-12-08 deadline, for the CS 160 deliverables and for usability tests with shop workers. Patrick's desktop app (Tauri + Svelte, `patricklyc/delightfully-desktop`) proved the backend wiring, but its UI is plain and its native packaging (Rust host, PyInstaller sidecar, unverified macOS build) is weight the prototype doesn't need. This build replaces it with a phone-first web app served by the same backend.

Success: on a laptop, at phone width, a teammate can ask a question by voice or text, get each kind of answer the backend can return, post a miss to the board, answer and lead-approve it, and browse the documents by system, all against live Jev and Claude calls, with the screens matching the approved mockups.

## Goals

- A phone-first web app in the *Workbench* direction: dark, safety yellow, the number as the hero, a big hold-to-talk button in the bottom third.
- Voice and text input side by side, with a nudge to type when the shop is too loud.
- Every backend verdict shown as its own state (below).
- Job context: the current vehicle, sent with every question.
- A question board with employee IDs, severity, Helpful votes and a lead gate.
- A document library browsed by system, filtered by vehicle, with search.
- Session history, a full passage view and a debug drawer for the team.

## Non-goals (tabled by Travis, 2026-11-09)

- Milestone-2 Task 8 (the 20-label check and the split lock), Task 9 (anchor check against the OSHA PDF), Task 10 (spoken recordings).
- Patrick's native packaging and release gates: PyInstaller onedir, manifest hashing, the macOS DMG workflow, the Tauri host. That code stays on its branch, untouched; it isn't maintained against the new protocol.
- Hosting, real devices over the network, HTTPS. Localhost first; the design keeps the `127.0.0.1` bind.
- Real login. Employee ID is an identifier, not authentication.
- Owner-side document upload, photo attachments, push notifications, other trades or languages.

Milestones 3 to 5 (pick tuning on dev, planted-defect verifier eval, one frozen scoring session on test) were **not** tabled. They are not part of this build and must not be broken by it (see Constraints). **They tune and score the request the app actually sends (ask-v2, with severity)**, Travis's call on 2026-11-09. Milestones 3 and 4 run on dev. Milestone 5 needs the locked split, so it waits until someone does the tabled Task 8.

## Anti-goals

- **A board answer must never look like a document answer.** If a worker can mistake a coworker's guess for shop guidance, the product has failed, even if every screen works.
- **No high-severity board answer in Ask** until a lead has put it into the shop documents.
- **An outage must never read as "not in the documents".**
- **No design that "reads like AI":** no coloured left-edge bars on cards, no oversized pills for counts, no uneven button sizes. Travis rejected each of these in review.

## Decisions made by Travis

| Topic | Decision |
|---|---|
| Platform | Web app, phone/tablet-first, served by the FastAPI backend |
| Backend base | `uv-fastapi` with `milestone-2` merged in; new branch `web-app`; PR so Patrick reviews |
| Phone access | Localhost first; real-device HTTPS later |
| API keys | Server-side `.env` (0600, git-ignored); the page never sees or sends keys |
| Voice flow | Ask straight after release; the answer shows what was heard; no confirm step |
| Visual direction | *Workbench* (option A) |
| Board storage | SQLite now, behind a storage interface so Postgres (Neon or Supabase) can replace it when the backend is hosted |
| Identity | Employee ID required; name and role shown on every post; no anonymous posting |
| High severity | ~~No board answer is served in Ask until a lead adds it to shop docs~~ Superseded: no board answer is served in Ask at all in this build (see "Board answers in Ask") |
| Doc hierarchy | System, then job; the vehicle is a filter; search stays |
| Milestones 3–5 | Measure ask-v2, the request the app sends; milestone 5 waits for the split lock |
| Severity check | Deferred with the serving gate (nothing in this build serves board answers) |
| Installs | Approved: `uv` and `pnpm` from Homebrew, the front-end packages from Patrick's lockfile, the Whisper model file |
| Lead role (after Codex review, 2026-11-09) | Role-play on synthetic data: a fictional roster and a clearly marked demo; no real authority is claimed, so there is no lead login |
| Board answers in Ask | **Pointer only** for the hi-fi: Ask never shows board answer text; a miss links to a related or identical thread. Severity is still tagged and shown. The serving gate and its paid evidence are deferred until after 2026-12-08 |
| Add to shop docs | A labelled "Added from the board" note appended to a document in Docs only; Ask never searches it. The real OSHA bulletin and other-vehicle targets are blocked |
| Pilot data | Scripted synthetic questions and fictional people only; real worker text waits for a separate team data-use decision |
| Pilot modes (after Codex round 2) | `team` mode: free text from team members, as the original design allows. `session` mode, used with any outside participant: only lines from an approved script catalog are accepted, checked before any vendor call or board write |
| Confirm screen | Simplified: no severity and no "Already checked" before posting; severity is set at post time and shown on the Posted screen |
| Review | Codex reviews code at build checkpoints instead of more plan rounds |

## The screens

All of these are in the approved mockups. Text below is what the builder can't read off the pictures. **Where this document and the mockups disagree, this document wins.** Known deviations: no number on chooser tiles; no "tidied" question; no severity or "Already checked" on the confirm screen; no screen that shows a board answer inside Ask (the mockup's "next time someone asks, low severity" screen is not built); the Posted screen's high-severity line reads "High severity · ask the simulated lead to review"; a demo label stays visible on board and note views; the answer hero shows the single checked value of a PASS answer (exactly one distinct number and unit anywhere in the text, otherwise no hero), not only a value the answer leads with; the answer-card buttons are 46px per the plan; busy and the worker's own Cancel show a neutral status ("Busy, try again in a moment.", "Cancelled") with the question kept, and red stays for a real outage (Travis, 2026-11-10, Codex frontend review P1 #12); Record a tip exists in team mode only and makes no severity call (a tip is stored high and unclassified); a synthetic contacts directory shows in Docs only and never reaches Ask; crew words widen Docs search only, never Ask (2026-11-10, needs-gaps plan).

### Ask

- **Header:** wordmark on the left, vehicle chip on the right (yellow when a vehicle is set, grey "Any vehicle" when not). Tabs under it: Ask, Board, Docs. The Board tab carries a yellow count badge when someone has answered one of this worker's posts.
- **Input:** a Voice/Type switch above the thumb zone. Voice mode: hold to talk, or tap to start and tap to stop; while recording the button turns orange and shows a level meter; release sends. Type mode: a large field, a large send button and suggestion chips built from part names in the documents. The mode is remembered for the session.
- **Too loud:** when a recording comes back empty or as non-speech, show "It's loud in here", with "Type it instead" as the main action and "Try again" as the second. Never switch modes on its own.
- **Heard line:** every answer starts with `Heard: "<transcript>"` so a mishearing is visible.

### Answer states

| Backend result | Label | Body | Actions |
|---|---|---|---|
| `PASS` / `RERUN_PASS` | none | the number large (when the answer leads with a number and unit), one line of answer text, source link `Doc › Section` | warnings from the same document, word for word, on **yellow caution stripes** |
| `QUOTED` (hazard) | "Safety rule · read word for word" (yellow) | the passage exactly, on **yellow caution stripes** | none |
| `FAIL` | "Unconfirmed · closest passage" (orange) | the passage, on **orange caution stripes** | none |
| `NONE` | "Not in your shop's documents" (orange) | "ShopTalk won't guess" plus one line | **Post to board** (yellow) and **Browse docs**, the same size, side by side |
| `NONE` with an identical thread (same question after normalisation, same vehicle) | as above, plus a notice whose words follow the thread's state: "On the board · no answer yet", "On the board · answered, not approved", or "On the board · a lead approved an answer" (never the answer text) | | **Open on board** replaces Post to board, so the question isn't posted twice |
| `NONE` with a related thread (not identical) | as `NONE`, plus a plain line "A related question is on the board" with a link | | **Post to board** stays available |
| Ambiguous (documents disagree and the question names no vehicle or side) | "Which vehicle are you on?" when the candidates differ only by vehicle; "Which one are you working on?" otherwise | one tile per candidate document: title, vehicle, section heading. **No number on the tiles** (a number there would be unchecked; this differs from the mockup) | tapping a tile sets the vehicle and re-asks, which returns a checked answer |
| `ERROR` or cancelled | "Couldn't reach the answer service" (red); busy and cancelled are neutral (see Known deviations) | "This isn't a no; your question is kept" | **Ask again**, full width |

Yellow means definitive (a document, or a lead's confirmation). Orange means shown but not definitive. These are the only two stripe colours.

### Board

- **Sign in once per device:** enter an employee ID, then see "That's Jordan R., Technician · Bay 3" from the roster, with "Not you?". Unknown IDs are refused.
- **Confirm before posting:** the question exactly as heard or typed, with no model rewrite (editable, or hold to re-say), the removable vehicle and job tags, and "Posting as <name> · ID". No severity and no search claim before posting. Cancel and Post are the same size.
- **Posted:** a checkmark, who can answer, the severity set at post time, and for high severity "High severity · ask the simulated lead to review". Actions: View board, Back to job.
- **Feed:** filter chips (Open, Mine, Answered, vehicle, system) in a row that scrolls and fades at the right edge. Every card has the same layout: the question, then who and when, then fixed-size labels for severity and status. Status is shown only as Open or Lead OK. The answer count is an italic `*2 answers` line at the bottom of the card, never a pill.
- **Question page:** the question, who asked and their role, an orange-striped gate notice if severity is high, then answers. A lead explicitly approves **one** answer per post, either their own or a technician's. That answer becomes *Lead OK* and comes first with a yellow outline. Ask never shows it. The rest sort by Helpful votes (one vote per employee per answer). Only leads see **Add note to document**, on the approved answer; the dialog confirms the note's vehicle, system and job scope. At the bottom is a composer with text and mic.

### Docs

- **Home:** search on top, then vehicle chips (one per vehicle plus "All vehicles"), then a 2×2 grid of system tiles with counts. "Shop safety" always shows and has a yellow border because it covers every vehicle.
- **Search:** opened from a `NONE` answer, it comes prefilled with the missed question's content words and filtered to the vehicle. When no section matches every search word it says "No section matches all search terms", then lists related sections with the matching words highlighted.
- **System:** the jobs with step and hazard counts, then the board threads tagged with that system, under their own heading.
- **Document outline:** title, the synthetic-document banner, then every section with a fixed-width type label: Overview (`task`), Step, Hazard (yellow), Background (`train`, renamed from "Explainer": the why behind a step, never an instruction). Actions: **Ask about this** (sets the vehicle and job) and **Post to board**.
- **Full passage:** opened from any source link, scrolled to the cited section with the cited sentence highlighted, with neighbouring sections visible.

### History and debug

- **Session history:** this device's questions in this session, newest first, each row showing the number, SAFETY or NOT IN DOCS; tapping a row reopens the answer.
- **Debug drawer:** long-press the wordmark. It shows verdict, type, severity, the pick, Jev probabilities, shortlist size, stage timings, cost, and the config and corpus hashes. It's for the team during usability tests.

## Backend changes

### Merge and launch

- Merge `milestone-2` into `web-app`. A dry run (`git merge-tree`) shows conflicts only in `CLAUDE.md`, `README.md` and `docs/HANDOFF.md`. Code and corpus merge cleanly, which brings in the 131-passage corpus, the pool and the checks.
- Add a web launch mode next to Patrick's stdin-bootstrap sidecar. The sidecar stays as it is. The new mode reads keys from `.env`, binds `127.0.0.1` on a fixed port (5057, as in `docs/design.md`) and serves the built front end at `/` and the API on the same origin. It has to stop other local web pages from calling the API: a token minted at launch and handed to the page same-origin, a `Host` check, and a custom request header, with no CORS. Patrick's `PrivateBoundary` limits on body size and parsing stay.

### Protocol 2

Protocol 1 is frozen for the desktop host. The web app needs more fields, so bump to protocol 2 and keep every v1 field. There is **one schema set, at version 2**. Patrick's stdin sidecar mode keeps working and its tests (`test_sidecar.py`, `test_schemas.py`, `test_server.py`) move to version 2. The desktop app would need its own protocol bump to talk to this backend; the PR says so.

- `AskRequest`: optional `vehicle` (one of the vehicles in the corpus, or absent) and optional `job` (a document id). The vehicle narrows the shortlist to that vehicle plus all-vehicle documents and feeds the existing context check, so "bracket bolt torque" with the Tarn sedan set never picks the Larch pickup's 129 ft-lb. **`job` does not affect retrieval or the answer.** It only tags board posts and history. It is set by the document of the last answered question or by "Ask about this", and it shows only as a removable tag on the confirm-post screen.
- `AskResponse`: add
  - `severity`;
  - `candidates`, filled when the pipeline returns `ambiguous_job`, as one entry per matching document with its vehicle and the relevant passage, for the "which vehicle?" screen;
  - `board`, a metadata-only pointer (post id, severity, status, identical) to a matching thread, never its text;
  - `debug`, the Jev probabilities, shortlist size, reasons, timings and costs.
- New routes for the board, roster and docs, with exact shapes in the plan (Task 9).

### Severity (a new Jev question)

- Add a `severity` choice question (`high`, `medium`, `low`) to the existing Jev pick request. The request stays one call. It goes through `jev.validate` like every other answer.
- For the pilot the levels are: **high** for torques, specs, measurements and safety; **medium** for procedure and order; **low** for locations and shop logistics. They live in the prompt and config files, so a shop could later set its own levels and decide which ones need lead approval. The team defines them for the pilot.
- **Severity of a post:** set at post time by one severity-only Jev call on the exact posted text, through the services layer with a deadline and usage accounting, outside any database write. An invalid reply stores high and marks the post unclassified.
- **Fail closed:** if the severity answer is missing or invalid, or the whole request is an `ERROR`, treat the question as high.
- **Measurement sanity (deferred with the serving gate):** before anyone trusts the gate, run a labelled check set of at least 40 questions, at least half of them questions the documents do *not* answer (the population the gate actually sees), at least 16 labelled high including some with no trigger words. Never rows from the held-out pool. A teammate labels blind and agreement is reported. Every high must come back high in every run (3 runs × 2 option orders through the severity-only request), reported with a 95% interval. The result is committed with the prompt and rows hashes, and **the gate opens only when the config flag is on and a committed passing result matches the current hashes**. A guard that works produces no event, so this check is the only evidence the gate does anything.

### Board, roster and promotion

- **Storage:** SQLite tables for posts, answers, votes and notes. They go in their own database file under the data directory, behind a small storage interface, so Postgres can replace it later without touching routes.
- **Roster:** a JSON file the team writes, giving employee ID, name, role (`technician` or `lead`) and bay. Roles decide who sees Add to shop docs and whose answer counts as Lead OK.
- **Matching for "already on the board":** *identical* means the same normalised question and the same vehicle, job and system; *related* means at least two distinct original content words in common. No embeddings.
- **Serving rule (deferred, not built for the hi-fi):** in Ask, only answers on a lead-approved post can appear, and only when the gate is open, the post's severity is not high, **and the asking question's own severity is not high** (unknown counts as high). When a lead approves an answer, the answer text is rated too and the post keeps the higher severity, so a low question with a torque in its answer is not served. A match needs at least two shared content words. Ask points to the thread instead whenever it doesn't serve.
- **Add to shop docs (hi-fi scope):** a lead appends the approved answer as a note at the end of a document in Docs, labelled "Added from the board by <name>, <date>", carrying the author, approver and publisher. The target must be an app-owned synthetic document matching the post's vehicle and system (never the OSHA bulletin, never another vehicle). Ask never searches notes. Undo removes it. The fuller design below, where promotions feed Ask, is deferred.
- **Deferred: promotion into Ask.** A lead turns the approved answer into a new document section. The lead picks the target document (default: the post's job), the section type (step, hazard or background) and the heading (prefilled from the question). The vehicle and system come from that document. The lead can undo it. In Ask, a promoted section answers like any document section and keeps the yellow treatment, plus one line under the source: "Added from the board by Dana M., 2026-11-12". It is now a shop document, so the board anti-goal no longer applies to it.
- The promoted section must not renumber existing chunk ids or change `corpus/`. Promoted entries live in the board database, are indexed into a runtime copy of the corpus index, carry `provenance: board, approved by <name>`, keep the target document's synthetic banner, and are left out of every eval run. A retrieval hash (corpus plus promotions) goes in the log and the debug drawer so a leak into an eval or a session is detectable.

### Context and ambiguity gates

Patrick's `PARTS` and `SIDES` word lists in `app/pipeline.py` were written for the 5-document corpus. On the 16-document corpus, "coolant capacity" matches every document and "lug nut torque" matches two Tarn sedan jobs, so most questions would come back NONE. Rebuild both lists from the corpus vocabulary (the part names in headings and front matter, the source `evals/exempt.txt` already uses). Keep Patrick's rule that competing documents make a question ambiguous, whether they differ by vehicle or by side (front vs rear), and fold plurals so "bolt" and "bolts" match. The vehicle chip counts as naming the vehicle. Measure the new gates against a frozen copy of Patrick's: any question his gates refuse and the new ones answer is listed for Travis and Patrick to approve one by one. The vocabulary lives in its own versioned file (`prompts/gates-v1.txt`); `evals/exempt.txt` is never edited, because it is the paraphrase rule's instrument and part of the split-lock hash. It changes Patrick's safety logic, so the PR calls it out for his review.

### Corpus

- Systems (Brakes, Fluids & filters, Electrical, Shop safety; the engine air filter goes under Fluids & filters, so the home grid stays 2×2) live in a versioned sidecar, `prompts/systems-v1.json`, keyed by document. No corpus file is edited: the five milestone-1 files are byte-frozen by test.

## Front end

- **Stack:** Svelte 5 + Vite + TypeScript, at the versions Patrick's lockfile pins. The build goes to `web/dist`, served by FastAPI. Reuse Patrick's `src/lib/audio.ts` and `pcm-worklet.js` from `patricklyc/delightfully-desktop` at commit `bada4c0` (private repo; Travis has access through `gh`), which already turn browser audio into the 16 kHz mono PCM16 WAV that `/transcribe` checks for; Patrick's repo has no license file, so his written OK comes first; if he declines, the same interfaces are written independently.
- **Visual system:** the mockup CSS is the reference for colours, stripes, type sizes and the button grid. Define the colours once as tokens.
- **State:** session history and input mode are kept in this tab's memory. The employee ID is kept on the device.

## Constraints

- `corpus/` values are invented. The synthetic banner shows on every passage and document view.
- Tests come first. The suite passes with warnings as errors (`-W error::ResourceWarning`) before any paid run, and offline tests stay offline.
- Every Jev reply goes through `jev.validate`, and the model stays pinned to `jev-1.13.0`.
- Chunk ids stay positional; `tests/test_db.py` guards the gold ids. Nothing in this build reorders corpus sections.
- Milestones 3 to 5 must still be runnable on `corpus/` alone: board content and promotions stay out of evals, and the prompt and config hashes change only by recorded version bumps (`ask-v2`, `config-v2`, `gates-v1`).
- The split is unlocked, so this build does not read `evals/pool.jsonl` or run `evals.m2_check`; smoke questions come from milestone-1 rows, and session mode accepts only the approved script catalog, which is never derived from the pool.
- `docs/HANDOFF.md` is replaced, never appended to, whenever the state changes.
- Keys stay in `.env`. Audio is sent only to the local Whisper and never to a vendor.
- Paid calls need Travis's go-ahead per session. Patrick's CLAUDE.md records spend so far as USD 0.0004.

## Setup (approved by Travis, 2026-11-09)

- `uv` (from Homebrew) to sync Patrick's locked Python environment on macOS. His commands assume a Linux uv path.
- `pnpm` (from Homebrew) and the front-end packages from Patrick's lockfile.
- The local Whisper model file (`ggml-base.en.bin`, 148 MB data download into `models/`, git-ignored). It's needed only for voice.
- `@playwright/test` 1.64.1 for browser acceptance, run against the installed Chrome (`channel: "chrome"`), so no browser download.

## Left to the builder

The route shapes beyond those named above; the component structure; how the launch token reaches the page; the debug drawer's layout; the board's polling interval for the Board badge; the suggestion-chip vocabulary; the exact "too loud" detection, as long as an empty transcript always triggers it; and the system each document is assigned to, which a teammate can review.

## Known limits (say so wherever this is demoed)

- One author wrote the corpus and the questions. The documents are synthetic, two fictional vehicles, plus one real OSHA bulletin.
- The severity levels are the team's pilot guess, not a shop's own rules.
- Employee ID is not authentication, and the lead role is role-play: anyone can sign in as any fictional person, including a lead. The app says so on the sign-in screen.
- Board answers never appear in Ask in this build, and board notes never feed answers.
- It runs on localhost only, so a real phone needs the HTTPS step that has been tabled.
