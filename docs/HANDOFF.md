# ShopTalk web app: Keshav's Ask / Answer / Approve rebuild merged into `main` (PR #2); hosted demo redeployed with it; waiting on Patrick's gate and protocol reviews

_Last updated: 2026-12-04 15:20 PST on Travis's laptop (`Travis's MacBook Pro`). Supersedes: the 14:56 version of this file.
Audience: Travis's next session, a fresh agent, Patrick or a teammate. Pick-up notes._

_This file keeps one name and is rewritten in place whenever the state changes. It is never
appended to and never copied to a dated file._

## Pick up here

- **First action:** `git switch main && git pull --ff-only && git log --oneline -1`; expect this handoff's commit or later.
- **Resume prompt** (paste into a fresh session):
  > Read `docs/HANDOFF.md`. Then do the next step Travis names (agents have no default step left: Next steps 1 to 7 are human or teammate steps; ask before starting 8 or 9). Never read `.env`, never open `evals/pool.jsonl`, run nothing paid, start new work on a branch off `main`, and fetch as its own step right before any push.
- **Who does what:** most steps are open to any teammate (claim it in the team chat, work on a branch, open a PR). Travis-only: the gate review (with Patrick), the custodian tests (they read the held-out pool), the paid smoke (his keys) and redeploying the hosted demo after app changes (his Vercel project; `docs/web-app.md`, Hosted team demo (Vercel)). Patrick-only: the protocol decision and the review of PR #2's routes. Team plan for teammates: `build/reports/shoptalk-next-steps-2026-11-10.pdf` (not in Git).
- **Session rules:** fetch immediately before any push and confirm the target is not behind, as its own step. `web-app` (merged, kept) tracks `origin/uv-fastapi`, so never bare-push from it. Agents prepare human steps (the probe, consent recordings, approvals); they never perform them. Teammates and their agents push only their own branches, never `main`.

## What this is

ShopTalk (CS 160 Team 20) lets a hands-on worker ask a question by voice or text and get a short answer drawn only from the shop's own documents. Since PR #2 the app has three tabs (Ask, Answer, Approve) plus a Docs sheet: a miss goes to the crew from the answer, technicians answer or share a tip, and a simulated lead approves (optionally editing), rejects or saves an answer for later, then files it in a document as a labelled note, with a suggested document ranked by local search (no model). Every board change is logged per person in Activity and can be undone; each document keeps a note version history a lead can restore. This build is the hi-fi prototype: a phone-first Svelte front end served by the FastAPI backend. Every value in `corpus/` is invented, and the auto shop stays the demo domain.
**Scope:** this repo only. Team research lives in the team Google Doc (Proj 03, id `1GEOqP9shogjrQrvr3f46vrAEtUkVvki2PFGWxR2lctA`); Patrick's desktop prototype is not part of this build.

## Status

- **Git:** `main` on `origin/main` (private `travisstephenfraser/cs160-delightfully-ai`), this handoff's commit after `235b97b`, the merge of PR #2 (`keshav/ux-simplify`, Keshav's rebuild, https://github.com/travisstephenfraser/cs160-delightfully-ai/pull/2), merged 2026-12-04 after one change request (undo and restore could republish a note whose approval was gone; fixed in `946a476`, edited-by marker in `6f197c1`). `keshav/ux-simplify` and `gate-relabel` are merged and can be deleted. Uncommitted: none after this commit.
- **This file:** tracked; the devbox sees it after a pull. The repo is private.
- **Tests (2026-12-04, on `6f197c1`, the commit merged as `235b97b`):** `uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t .` 597 OK, 11 skipped (custodian, not run); `pnpm --dir web test` 292 passed; `pnpm --dir web check` 0 errors; `pnpm --dir web build && pnpm --dir web e2e` 222 passed (74 per viewport: 390×844, 360×740, 1180×820), fake providers. Planted check: reverting the note-backing fix turned 5 of the new `tests/test_board_activity.py` tests red. The custodian tests were not run.
- **Live surface:** https://shoptalk-mockups.vercel.app/app (team demo, fake answers, behind a team code Travis holds; it is `SHOPTALK_DEMO_CODE` in the Vercel project). Redeployed 2026-12-04 from `511f1cb` (deployment `dpl_j7FXsE3z3wDbBPp8RzBqrtK5kbjD`); the board started empty. Checked without the code: `/app` shows the code form, `/api/health` and `/assets/*` answer 401, the mockups at `/` answer 200; the signed-in view was not checked. Mockups at the same domain root, unchanged. Design system: https://claude.ai/artifact/3s2V5ALvMspxjHouaqtmgr.
- **Environment:** laptop, repo root `~/Developer/UID/group-backend` (devbox root per `wiki-vault/_meta/machine-parity.md`). Python 3.13 via `uv`; Node 26 + pnpm. Secrets: `.env` (names only; never read it). No `~/.shoptalk-settings.env` and no Whisper model on this laptop yet. Not in Git: `.env`, `data/`, `web/node_modules/`, `web/dist/`, `web/test-results/`, `build/` (Vercel bundle, reports), `.superpowers/`.

## Verify on pick-up

```bash
git switch main && git log --oneline -1                          # expect: this handoff's commit or later
git fetch -q && git rev-list --left-right --count origin/main...main   # expect: 0  0
uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t . ; echo "exit $?"   # expect: OK (skipped=11), exit 0 (597 tests)
grep -n "PATRICK_VETO = " app/gates.py                           # expect: True
curl -s -o /dev/null -w "%{http_code}\n" https://shoptalk-mockups.vercel.app/api/health   # expect: 401 (team code required)
```

Known-answer probe: `tests/test_gates.py::test_fixture_ids_hold_their_values` pins the corpus torques (front bracket 79 ft-lb Tarn, 129 Larch; lug nuts 76 Tarn, 98 Larch).

## Testing levels

| Level | What works | Needs | Run |
|---|---|---|---|
| 1. Test app, fake answers | Everything clickable: every Ask state, Answer, Approve (edit, reject, later, suggested doc), tips, Docs with history and restore, Activity and undo, team and session modes; fake voice | Nothing | `uv run --locked python -m app.testing_app --mode team --port 5058` (or `--mode session`), open http://127.0.0.1:5058/ |
| 1b. Hosted team demo | Level 1 for the team, team mode only; the board can reset or differ between visits | The team code | https://shoptalk-mockups.vercel.app/app |
| 2. Real launcher, no keys | Docs, search, Answer, Approve, tips, notes, Activity; Ask only for unmatched questions (others get configuration required) | An empty settings file | `install -m 600 /dev/null "$HOME/.shoptalk-settings.env"`, then the launcher command in `docs/web-app.md` (Run it); http://127.0.0.1:5057/ |
| 3. Real answers and voice | Live Jev and Claude answers, local Whisper | Travis's keys in the settings file (paid, about 2 cents a question) and `--model-path` to a Whisper model; separate go-ahead for any paid call | `docs/web-app.md` (Run it, Paid smoke) |

Sign in with roster IDs 4417 (Jordan, technician) or 5120 (Dana, lead).

## Dates and deadlines

- **2026-11-17:** next COMPSCI 260A discussion (a natural slot for the gate review with Patrick).
- **2026-12-08:** hi-fi prototype due (Travis wants it well before).
- **2026-12-14:** standalone Claude Design closes; the design system already lives in the Claude artifact above.

## Next steps

In order. Owner in brackets; each ends with its done-check. Done 2026-11-10: Patrick has the brief (`build/reports/patrick-brief-2026-11-10.pdf`) and the team has the demo link and code. Done 2026-12-04: PR #2 merged and the hosted demo redeployed with it.

1. **Gate review with Patrick** [Travis, Patrick]: walk Proposed (Disputed first, then Eligible, builder-checked only; Refused downstream is moot on the whole-job route) and Withdrawn in `gate-flips.md`. If the t08 rows are ruled wrong picks, the rebuilt rule needs a fix before the veto comes off. Before turning the veto off, the 204 builder-checked rows and the 23 disputed ones need independent span labels and pipeline probes with a real draft (Codex P2). Keep `PATRICK_VETO = True` until both approve. Done when each row group is approved or rejected in the file.
2. **Patrick's protocol decision and PR #2 route review** [Patrick]: bump `delightfully-desktop` to protocol 2 (`docs/poc-contract.md`) or retire it; and review PR #2's new routes (`POST /api/board/answers/{id}/reject`, `GET /api/activity`, `POST /api/activity/{id}/undo`, `GET /api/docs/{doc}/history`, `POST /api/docs/{doc}/restore`, approve's optional `text`; table in `docs/web-app.md`). PR #2 was merged before this review, by Travis's call; any change he asks for lands as a follow-up PR. Done when the desktop host launches `main`'s backend or the contract doc says archived, and he has signed off the routes.
3. **Human checks** [open to any teammate, except the paid smoke: Travis, his keys]: the ten-screen anti-goal probe with a teammate who has not seen ShopTalk (`docs/web-app.md`, Anti-goal probe); compare `web/test-results/screens/` with the mockups; the paid smoke (needs Travis's go-ahead); the voice test with consent and a local Whisper model. Done when each result is recorded in `docs/web-app.md`.
4. **Fix and approve `prompts/session-catalog-v1.json`** before any participant session [open: a teammate rewords the lines in a PR with a test pinning each line's state; the team approves]. `q-steps-rear-pads` and `q-fail-crush-washer` cannot reach their written state; "walk me through the rear brake pad replacement" with the Tarn chip works. Done when its `status` says approved.
5. **Run the custodian tests** [Travis]: `SHOPTALK_CUSTODIAN=1 uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t . -v`; report pass or fail only.
6. **Next needs build** [whole team]: need 3 (capture as a byproduct of work) is still open; the cheapest real test is one capture point inside an existing routine, such as a job wrap-up, observed with a user (`docs/results/needs-trace.md`, Future work).
7. **PR #2 follow-ups** [open to any teammate]: tell the lead when a restore skips a note whose approval is gone (the backend skips it silently); rebuild what PR #2 removed and did not replace, if the prototype still needs them: the contacts directory (`GET /api/contacts` is kept, no screen uses it), highlighting the exact cited span, the Docs "searched for" crew-word line, and board filters and votes. Done when each is built or dropped in `docs/web-app.md`.
8. **Optional: shared board for the hosted demo** [open: a teammate writes the storage adapter; Travis connects the database in his Vercel project]: each Vercel instance keeps its own board. A hosted database (Postgres, or Redis through Upstash) connected in the Vercel dashboard plus a storage adapter would fix it.
9. **Parked, not blocking:** the whole-job route's pattern (`how … change`) catches duration questions ("how long does the oil change take", q14, q61 to q64, r21, r69), so if Jev types them task the worker gets NONE instead of the overview's minutes (conservative; found by the relabel probe, not fixed); permission-form questions can quote a hazard whose title names the part; disposal-hazard detection misses `shop-waste#5`, `shop-safety#4`, `osha-brake-clutch-asbestos#8` (both before the veto comes off). Codex P2s: asset-root resolution; tab-strip arrow keys and listbox focus; Docs search match highlighting; e2e mic path skipping the real WAV decoder; nested-scroll overflow detection; geometry checks that can skip their element; Ask "Heard" echo wrap; the wordmark ignores a screen-reader click and is a tab stop in session mode; the drawer focus trap skips its readouts; the spec's tip clause should add "shown Not rated".

## Shipped

- **Backend:** protocol 2; rebuilt context gates plus clause-level number binding (side, vehicle, asked unit kind) behind Patrick's veto; only a corpus hazard takes the safety quote; vehicle-scoped retrieval; SQLite board with posts, tips, answers, votes, one lead approval and Docs notes; session mode with its own board, using only the approved catalog text; `GET /api/contacts`; crew words widening Docs search only.
- **Front end (`web/`, rebuilt by Keshav in PR #2 from `docs/prototypes/shoptalk-v2.html`):** Ask first (voice hold or tap, typing, every answer state, badges for hazards, steps and failures, send a miss to the crew from the answer), Answer (type or hold to speak; share a tip in team mode, tagged by vehicle and job), Approve (approve, edit then approve with an "edited by" mark, reject, save for later, each with Undo; suggested doc ranked by local SQLite search), Docs (library with search, vehicle chips, system filter and sort; shop notes in their own block; per-document version history, restore by a lead), Activity (per-day log with undo).
- **Backend for the rebuild (PR #2):** reject, activity and undo, doc history and restore, approve with edited text; a note stands only while its answer holds the post's approval (undo and restore never republish one whose approval is gone); approve, reject and add-note refuse a withdrawn question.
- **Acceptance and hosting:** `app/testing_app.py` over fake providers; Playwright in both modes at three sizes; empty-key smoke; the Vercel team demo (`deploy/`, `docs/web-app.md` Hosted team demo).
- **Reviews:** two Codex code reviews (2 P0, 13 P1) and a Codex plan review, all fixed; reports in `~/Developer/UID/shoptalk-codex-review/review/`.

## Findings of record

- **Gate replay** (`docs/results/gate-flips.md`; unit = fixture rows, each a question × chip × candidate pick): 8,853 rows. Patrick's gate → shipped gate: answered→answered 137; answered→refused wrong pick 1,899; answered→refused right pick (Withdrawn) 52; refused→refused 6,413; held back by the veto (Proposed) 346, which are eligible raw picks, not checked answers: 23 disputed, 119 refused downstream by the whole-job route (pinned by `tests/test_proposed_routes.py`), 204 builder-checked only; empty shortlist 6. Fifteen planted errors, each caught. One author wrote the corpus, the questions and the labels.
- **Needs trace** (`docs/results/needs-trace.md`; design-level, offline, one author, not user-tested): needs 1, 2, 4, 5 partly met; need 3 open; roadway, tide and cross-site conditions open; tablets, P4 and P5 partly met.
- **Live demo lessons (2026-11-10):** every test passed, yet real browsers failed twice: Chrome sends `Origin: null` on a form POST from a no-referrer page, and Vercel ran six instances with six different tokens. Both are now pinned by tests.

## Key decisions (do not relitigate)

- **Web app, not the Tauri desktop shell:** phone-first, no native packaging for a hi-fi.
- **Shipped gate never looser than Patrick's (`PATRICK_VETO = True`):** the rebuilt gate changes his safety logic.
- **Board text never reaches Ask or a model payload:** tips therefore make no severity call and are stored high, unclassified, shown Not rated.
- **Crew words widen Docs search only:** the shared alias table feeds Ask's shortlist and the gates.
- **Busy and Cancel are neutral, red is an outage only** (Travis, 2026-11-10).
- **Session mode accepts only scripted lines and stores the catalog's own text.**
- **Hosted demo on Vercel behind a team code, team mode:** the app gates itself because Hobby deployment protection leaves a production domain public; the launcher stays localhost-only (`public_origin` is passed only by the demo).
- **Merge into Travis's `main`;** the auto shop stays the demo domain.

## Dead ends (do not retry)

- **Patching the gate word by word:** five rounds each closed one case and opened a neighbour; structural rules closed classes.
- **More plan-only Codex rounds** on the first plan: two rounds found real defects, then review moved to code.
- **Copying Patrick's audio code:** no license; the audio was written independently (`web/NOTICE.md`).
- **Vercel Deployment Protection for the demo:** on Hobby it leaves the production domain public; password protection needs Pro.

## Where things are

| What | Where |
|---|---|
| Run, routes, tests, probe sheet, paid smoke, hosted demo | `docs/web-app.md` |
| Plans and design (Known deviations) | `docs/superpowers/plans/2026-11-09-shoptalk-web-app.md`, `docs/superpowers/plans/2026-11-10-needs-gaps.md`, `docs/superpowers/specs/2026-11-09-shoptalk-web-app-design.md` |
| Needs trace, gate replay | `docs/results/needs-trace.md`, `docs/results/gate-flips.md` |
| Patrick brief | `build/reports/patrick-brief-2026-11-10.{html,pdf}` (not in Git) |
| Codex reports and packages | `~/Developer/UID/shoptalk-codex-review/` |
| Desktop contract | `docs/poc-contract.md` |

## Changelog

- 2026-12-04 15:20: hosted team demo rebuilt and redeployed to production from `511f1cb`; code gate re-checked from outside.
- 2026-12-04 14:56: PR #2 (Keshav's Ask / Answer / Approve rebuild) reviewed, one change request (note outliving its approval through undo or restore; docs), fixes verified with a planted revert, approved and merged as `235b97b`; hosted demo redeploy and Patrick's route review added to Next steps.
- 2026-11-10 19:10: steps opened to teammates; only Travis-only and Patrick-only steps keep a named owner; teammates may push their own branches.
- 2026-11-10 18:50: brief sent to Patrick; hosted demo link sent to the team.
- 2026-11-10 18:35: PR #1 (Proposed relabel) merged into `main` as `7b6d70f`.
- 2026-11-10 18:20: Proposed gate rows split into Disputed, Refused downstream and Eligible, builder-checked only, with a pipeline route test; t05 and t08 labels corrected; stale q37 mention dropped; Patrick brief updated to match.
- 2026-11-10 17:50: hosted team demo on Vercel (two live fixes), Patrick brief written, docs and `CLAUDE.md` refreshed, demo merged into `main`.
- 2026-11-10 13:05: merged `web-app` into `main` (fast-forward) and pushed.
- 2026-11-10 12:40: Codex review fixes and the needs-gaps plan built and reviewed.
