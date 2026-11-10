# ShopTalk web app: Codex fixes and the needs-gaps build done on `web-app`; next is Travis's merge to `main`

_Last updated: 2026-11-10 12:40 PST on Travis's laptop (`Travis's MacBook Pro`). Supersedes: the earlier 2026-11-10 version of this file.
Audience: Travis's next session, a fresh agent, Patrick or a teammate. Pick-up notes._

_This file keeps one name and is rewritten in place whenever the state changes. It is never
appended to and never copied to a dated file._

## Pick up here

- **First action:** `git switch web-app && git log --oneline -1`; expect `b563f24 Needs gaps final fix 8: …` or a later handoff commit.
- **Resume prompt** (paste into a fresh session):
  > Read `docs/HANDOFF.md`. Then do the open item Travis names (default: the merge checklist in Open items 1, only on his word). Never read `.env`, never open `evals/pool.jsonl`, run nothing paid, and never push without fetching first as its own step.
- **Human-only steps:** say go on the merge; approve the session script; run the custodian tests; review the gate flips with Patrick; the teammate probe, screenshot comparison, paid smoke and voice test (Open items).
- **Session rules:** fetch immediately before any push and confirm the target is not behind, as its own step. `web-app` tracks `origin/uv-fastapi`, so a bare `git push` would land on that branch: always name the branch. Agents prepare human steps; they never perform them.

## What this is

ShopTalk (CS 160 Team 20) lets a hands-on worker ask a question by voice or text and get a short answer drawn only from the shop's own documents; misses go to a role-play question board where a simulated lead can approve an answer and add it to a document as a labelled note. This build is the hi-fi prototype: a phone-first Svelte front end served by the FastAPI backend on `127.0.0.1`. Every value in `corpus/` is invented, and the auto shop stays as the demo domain.
**Scope:** this repo only. Team research lives in the team Google Doc (Proj 03, id `1GEOqP9shogjrQrvr3f46vrAEtUkVvki2PFGWxR2lctA`); Patrick's desktop prototype is not part of this build.

## Status

- **Git:** branch `web-app`, HEAD `b563f24`, 93 ahead of its upstream `origin/uv-fastapi`, unpushed. Against `origin/main` (fetched 12:38): 0 behind, 98 ahead, so the merge is a fast-forward. Remote `git@github.com:travisstephenfraser/cs160-delightfully-ai.git` (private). Uncommitted: this file only.
- **This file:** tracked; the devbox sees it after it is committed and pushed. The repo is private.
- **Tests (2026-11-10, at `1d2a02b`, docs-only commits since):** `uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t .` 532 OK, 11 skipped (custodian); `pnpm --dir web test` 306 passed; `pnpm --dir web check` 0 errors; `pnpm --dir web build && pnpm --dir web e2e` 231 passed (77 per viewport: 390×844, 360×740, 1180×820).
- **Live surface:** none. No paid call, real speech or participant session has run on this branch. Mockups: https://shoptalk-mockups.vercel.app. Design system: https://claude.ai/artifact/3s2V5ALvMspxjHouaqtmgr.
- **Environment:** laptop, repo root `~/Developer/UID/group-backend` (devbox root per `wiki-vault/_meta/machine-parity.md`). Python 3.13 via `uv` (`.venv`); Node 26 + pnpm (`web/node_modules`). Secrets: `.env` (names only; never read it). An unrelated python process listens on 127.0.0.1:8765. Not in Git: `.env`, `data/`, `web/node_modules/`, `web/dist/`, `web/test-results/`, Whisper models, `.superpowers/` (build ledgers and task reports).

## Verify on pick-up

```bash
git switch web-app && git log --oneline -1                      # expect: b563f24 or a later handoff commit
git fetch -q && git rev-list --left-right --count origin/main...web-app   # expect: 0  98 (or more on the right)
uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t . ; echo "exit $?"   # expect: OK (skipped=11), exit 0
grep -n "PATRICK_VETO = " app/gates.py                          # expect: True
grep -c '"phone": "555-01' corpus/contacts.json                 # expect: 7 (all contacts fictional)
```

Known-answer probe: `tests/test_gates.py::test_fixture_ids_hold_their_values` pins the corpus torques (front bracket 79 ft-lb Tarn, 129 Larch; lug nuts 76 Tarn, 98 Larch).

## Dates and deadlines

- **2026-12-08:** hi-fi prototype due (Travis wants it well before).
- **2026-12-14:** standalone Claude Design closes; the design system already lives in the Claude artifact above.

## Open items

In order. Owner in brackets.

1. **Merge to `main`** [Travis says when]. `git fetch`; confirm `origin/main` has not moved past `web-app`'s base; `git switch main && git merge --ff-only web-app`; run both suites; `git push origin main` (never a bare push). Then tell Patrick, since his `uv-fastapi` work is included.
2. **Next needs build** [Travis]: need 3 (capture as a byproduct of work) is still open. The cheapest real test is one capture point inside an existing routine, such as a job wrap-up, observed with a user. `docs/results/needs-trace.md` lists the rest of the future work.
3. **Approve `prompts/session-catalog-v1.json`** before any participant session [Travis]. `q-steps-rear-pads` and `q-fail-crush-washer` cannot reach their written state under the shipped gate; "walk me through the rear brake pad replacement" with the Tarn chip works (`docs/web-app.md`).
4. **Run the custodian tests** [Travis]: `SHOPTALK_CUSTODIAN=1 uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t . -v`; report pass or fail only.
5. **Review `docs/results/gate-flips.md` with Patrick before ever setting `PATRICK_VETO = False`** [Travis, Patrick]. Codex flagged that the 346 Proposed rows are eligible raw picks, not verified answers (both `t08` rows mislabel the alternator wait); relabel them before the review.
6. **Parked shipped-gate items** before the veto comes off or participants get free text: permission-form questions can quote a hazard whose title names the part; disposal-hazard detection misses `shop-waste#5`, `shop-safety#4`, `osha-brake-clutch-asbestos#8`.
7. **Human checks, prepared not performed** [teammate, Travis]: the anti-goal probe (now ten screens, including the tip thread and tip note; sheet in `docs/web-app.md`); compare `web/test-results/screens/` with the mockups; the paid smoke (nine `first_signal` asks, needs Travis's go-ahead); the voice test with consent and the local Whisper model.
8. **Remaining Codex P2s, not blocking merge:** public asset-root resolution against the build dir (`app/web.py`); tab-strip arrow keys, tabpanels and the vehicle listbox focus; Docs search match highlighting; e2e mic path skipping the real WAV decoder; the overflow detector missing nested scrollers; geometry and hero-colour checks that can skip their element; the Ask "Heard" echo and History rows lack long-token wrap; the wordmark (debug drawer opener) ignores a screen-reader click and is a tab stop in session mode too; the drawer's focus trap skips its scrollable readouts; the spec's tip clause (design spec line 67) should add "shown Not rated".
9. **Patrick: bump `delightfully-desktop` to protocol 2**, or the desktop host stops working against this backend (`docs/poc-contract.md`).

## Shipped

- **Backend:** protocol 2; rebuilt context gates plus clause-level number binding (now also side, vehicle and the asked unit kind) behind Patrick's veto; only a corpus hazard chunk takes the safety quote; vehicle-scoped retrieval; SQLite board with posts, tips, answers, votes, one lead approval and Docs notes; session mode with its own board file, using only the approved catalog text; `GET /api/contacts`; crew words widening Docs search only.
- **Front end (`web/`):** Ask (voice hold or tap, typing, too-loud prompt, every answer state, neutral busy and Cancel, History that reopens answers), Board (role-play sign-in, feed, threads, posting, approving, notes, Record a tip from a job's page or the feed, tips shown Not rated), Docs (systems, full passages with the cited section highlighted, search with the crew-word line, Contacts and Who to call).
- **Acceptance:** `app/testing_app.py` over fake providers, Playwright in both modes at three sizes, empty-key smoke on the real launcher.
- **Reviews:** both Codex code reviews (2 P0, 13 P1) and the Codex plan review fixed; the first plan's ledger is under `.superpowers/sdd/2026-11-09-shoptalk-web-app/` (not in Git); the needs-gaps rulings are in its final report to Travis and the commit messages `6dae305..b563f24`.

## Findings of record

- **Gate replay** (`docs/results/gate-flips.md`; unit = fixture rows, each a question × chip × candidate pick): 8,853 rows. Patrick's gate → shipped gate: answered→answered 137; answered→refused wrong pick 1,899; answered→refused right pick (Withdrawn) 52; refused→refused 6,413; held back by the veto (Proposed) 346; empty shortlist 6. Fifteen planted errors, each caught. One author wrote the corpus, the questions and the labels.
- **Needs trace** (`docs/results/needs-trace.md`; design-level, offline, one author, not user-tested): needs 1, 2, 4, 5 partly met; need 3 open; roadway, tide and cross-site conditions open; tablets, P4 and P5 partly met.

## Key decisions (do not relitigate)

- **Web app, not the Tauri desktop shell:** phone-first, no native packaging for a hi-fi.
- **Shipped gate never looser than Patrick's (`PATRICK_VETO = True`):** the rebuilt gate changes his safety logic.
- **Board text never reaches Ask or a model payload:** a coworker's answer must never look like shop guidance; tips therefore make no severity call and are stored high, unclassified, shown Not rated.
- **Crew words widen Docs search only:** the shared alias table feeds Ask's shortlist and the gates.
- **Busy and Cancel are neutral, red is an outage only** (Travis, 2026-11-10).
- **Session mode accepts only scripted lines and stores the catalog's own text:** participants' words never reach Jev or Claude.
- **Merge into Travis's `main`;** the auto shop stays the demo domain.

## Dead ends (do not retry)

- **Patching the gate word by word:** five rounds each closed one case and opened a neighbour; structural rules closed classes.
- **More plan-only Codex rounds** on the first plan: two rounds found real defects, then review moved to code.
- **Copying Patrick's audio code:** no license; the audio was written independently (`web/NOTICE.md`).

## Where things are

| What | Where |
|---|---|
| Run, routes, tests, probe sheet, paid smoke | `docs/web-app.md` |
| Plans and design (Known deviations) | `docs/superpowers/plans/2026-11-09-shoptalk-web-app.md`, `docs/superpowers/plans/2026-11-10-needs-gaps.md`, `docs/superpowers/specs/2026-11-09-shoptalk-web-app-design.md` |
| Needs trace, gate replay | `docs/results/needs-trace.md`, `docs/results/gate-flips.md` |
| Codex reports and packages | `~/Developer/UID/shoptalk-codex-review/review/`, `~/Developer/UID/shoptalk-codex-review/` |
| Desktop contract | `docs/poc-contract.md` |

## Changelog

- 2026-11-10 12:40: Codex code-review P0/P1 fixes and the needs-gaps plan (contacts, tablet viewport, crew words, Record a tip, needs trace) built and reviewed; merge pending Travis.
- 2026-11-10 09:39: final review fix wave done; merge target set to Travis's `main`.
