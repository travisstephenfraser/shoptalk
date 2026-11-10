# ShopTalk web app built on `web-app`; every open step is a human one

_Last updated: 2026-11-09 on Travis's laptop. Supersedes: the milestone-2 handoff of 2026-10-16.
Audience: Travis, Patrick, a teammate, or anyone cloning the repo cold._

_This file keeps one name and is rewritten in place whenever the state changes. It is never
appended to and never copied to a dated file._

## Pick up here

- **Branch `web-app`** holds the whole ShopTalk build (plan
  `docs/superpowers/plans/2026-11-09-shoptalk-web-app.md`, Tasks 1 to 14). It is committed and
  **not pushed**. Its upstream is `origin/uv-fastapi`. Nothing is deployed.
- **What it is:** a browser front end (Ask, Board, Docs) served by this backend on `127.0.0.1`,
  answering a shop worker's question only from the shop's documents. Every value in `corpus/` is
  invented; the board's people and roles are fictional. How to run it, the routes and the tests:
  [`web-app.md`](web-app.md).
- **First action:** run the checks under [Verify on pick-up](#verify-on-pick-up). They are offline
  and free.
- **Nothing below is done by an agent.** Each open item needs Travis, Patrick or a teammate.

## Open items

In rough order. Owner in brackets.

1. **Run the custodian tests** [Travis]. They read the held-out pool, so only Travis runs them, and
   reports pass or fail only:
   `SHOPTALK_CUSTODIAN=1 uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t . -v`
2. **Review `docs/results/gate-flips.md` before ever turning `PATRICK_VETO` off** [Travis and
   Patrick]. `app/gates.py` ships `PATRICK_VETO = True`: the new context gates AND Patrick's
   original gate, so the shipped gate is never looser than his. Review the Proposed list (rows the
   new rule would answer but the veto refuses; nothing is approved yet), the Withdrawn answers, and
   the rules that decide them (the "why" rule, the operation-word binding, and the duration rule).
   The veto stays on until both of you approve the list.
3. **Fix the parked shipped-gate items before the veto is lifted or participants get free text**
   [whoever takes the gate work]. Both are pre-existing and off-topic (hazard text, not a wrong
   number), and session mode keeps participants away from them today because it accepts only
   scripted lines:
   - permission-form questions ("can i", "can you", "should i") quote any hazard whose document
     title names the part. The fix: require the part in the hazard's own sentence and drop the
     title fallback in `app/gates.py`.
   - disposal-hazard detection misses `shop-waste#5`, `shop-safety#4` and
     `osha-brake-clutch-asbestos#8` ("can you tell me about the oil filter" quotes `shop-waste#5`).
4. **Approve `prompts/session-catalog-v1.json` before any participant session** [Travis]. It is
   marked "pending Travis's approval" and the launcher prints that status in session mode. Two of
   its lines cannot reach their written state under the shipped gates (found in Task 14):
   `q-steps-rear-pads` ("walk me through changing the rear pads") ends NONE because "changing" is
   not a whole-job word, and `q-fail-crush-washer` ("why is the crush washer replaced") ends NONE
   because both oil-change documents have that section and the veto refuses the ambiguity. So no
   scripted line shows the QUOTED-steps state. Change the lines or the rules first; details in
   `web-app.md` (Finding for the script's approval).
5. **Run the Codex code reviews** [Travis]. Neither has been run. Both packages are in
   `~/Developer/UID/shoptalk-codex-review`: the backend review (prompt
   `CODEX_PROMPT_CODE_BACKEND.md`, Tasks 1 to 9) and the front-end and acceptance review (prompt
   `CODEX_PROMPT_CODE_FRONTEND.md`, Tasks 10 to 14). Fix every P0 and P1 before the PR to Patrick.
6. **Human checks that are prepared, not performed** [a teammate, then Travis]:
   - **The teammate anti-goal probe** (plan Step 2): a teammate who has not seen ShopTalk looks at
     the eight fixture screenshots out of context and fills in the one-page probe sheet in
     `web-app.md`. Any board or note screen read as shop guidance fails the build.
   - **Travis's screenshot comparison:** Playwright saves every screen to
     `web/test-results/screens/<viewport>/` (ignored by git; regenerate with
     `pnpm --dir web build && pnpm --dir web e2e`). Compare them with the mockups in
     `workbench.html` and `board.html` in `~/Developer/UID/shoptalk-codex-review/mockups/`
     (also at https://shoptalk-mockups.vercel.app).
   - **The paid smoke** (plan Step 4, needs Travis's go-ahead): only the nine enumerated
     `evals/first_signal.jsonl` asks in `web-app.md`, with the command there; record verdicts and
     the actual spend in `web-app.md`.
   - **The voice test:** with the speaker's consent and the approved local Whisper model
     (`--model-path`). No real worker audio goes into Git.
7. **Update the desktop host for protocol 2** [Patrick]. The backend now speaks protocol 2;
   `delightfully-desktop` still sends 1, so **protocol 2 breaks the desktop host** until it bumps
   its bootstrap and accepts the new fields (`docs/poc-contract.md`).
8. **Push and open the PR to Patrick** [Travis], after items 1 and 5. Fetch right before the push
   and confirm `web-app` is not behind its upstream.

The audio code (`web/src/lib/audio.ts`, the PCM worklet) was written independently for this build,
not copied from Patrick's front-end reference (`web/NOTICE.md`), so **no permission from Patrick is
needed** for it.

## Status

- **Git:** branch `web-app`, upstream `origin/uv-fastapi`, unpushed. The last commit is Task 14
  (acceptance, smoke, docs and handoff). The fetch after that commit is recorded in the Task 14
  report; fetch again right before any push, since the remote moves.
- **Tests on 2026-11-09:** Python suite 498 tests OK, 11 skipped (the custodian tests need
  `SHOPTALK_CUSTODIAN=1`); web unit tests 243 passed; `svelte-check` 0 errors; browser acceptance
  138 passed (69 per viewport, 390×844 and 360×740, installed Chrome, fake providers).
- **Live surface:** none. No paid call, no real speech and no participant session has run on this
  branch.
- **Not in Git:** `.env` and any settings file with keys (mode 0600), `data/`, `web/node_modules/`,
  `web/dist/`, `web/test-results/`, Whisper models, and the build log under `.superpowers/`.

## Verify on pick-up

```bash
git switch web-app && git log --oneline -1                                  # Task 14, or later
uv sync --locked --python 3.13 --group test
uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t . 2>&1 | tail -1   # OK (skipped=N)
pnpm --dir web install --frozen-lockfile
pnpm --dir web test && pnpm --dir web check
pnpm --dir web build && pnpm --dir web e2e                                  # needs Google Chrome installed
grep -n "PATRICK_VETO = " app/gates.py                                      # True, until item 2 is done
grep -n '"status"' prompts/session-catalog-v1.json                          # pending, until item 4 is done
```

## What was built

- **Backend (Tasks 1 to 9):** milestone 2 merged in; a systems map for the documents; protocol 2
  (context in, context and provenance out); rebuilt context gates with number binding, measured
  against Patrick's and held behind his veto; severity in the one Jev pick request; vehicle-scoped
  retrieval; a SQLite board with posts, answers, votes, a lead's approval and notes on documents;
  a metadata-only board pointer on NONE answers; and `python -m app.web`, the localhost web mode
  with a raw-Host check, a launch token in the served page, `X-ShopTalk`, team and session modes,
  and the server-owned session script.
- **Front end (Tasks 10 to 13):** Svelte 5 + Vite + TypeScript in `web/`, styled from the ShopTalk
  design-system tokens: Ask (hold-to-ask voice and typing, every answer state, the vehicle chooser,
  history, a team debug drawer), the Board (role-play sign-in, feed and filters, threads, posting,
  answering, approving, notes) and Docs (systems, outlines, passages with the cited span marked,
  search).
- **Acceptance (Task 14):** `app/testing_app.py` (the real routes over fake Jev, Claude and Whisper
  and a seeded board; never part of the product), Playwright specs in `web/e2e/` in both modes at
  both phone sizes, an empty-key boundary smoke against the real launcher
  (`tests/test_web_smoke.py`), and the docs. Fixes Playwright drove are listed in the Task 14
  report and the commit message.

## Key decisions (do not relitigate without the people named)

- **The shipped gate is never looser than Patrick's** (`PATRICK_VETO = True`) until he and Travis
  approve the flips.
- **Board text never reaches Ask or a model payload.** Notes show in Docs in their own block,
  marked simulated; serving lead-approved board answers in Ask is deferred (plan, Deferred).
- **Session mode accepts only scripted lines**, checked on the server before any provider call or
  board write, and runs only with the script's fictional roster.
- **Human steps are prepared by agents, never performed by them** (probe, screenshots, paid smoke,
  voice, custodian tests).
- **One button height everywhere (46px)**, tags 70px wide, no coloured edge accent on one side of a
  card; yellow means definitive, orange not definitive, red an outage only.

## Where things are

| What | Where |
|---|---|
| How to run, routes, tests, probe sheet, paid smoke, notes for milestones 3 to 5 | `docs/web-app.md` |
| Plan and design | `docs/superpowers/plans/2026-11-09-shoptalk-web-app.md`, `docs/superpowers/specs/2026-11-09-shoptalk-web-app-design.md` |
| Gate replay and the flips to review | `docs/results/gate-flips.md` |
| Desktop contract (protocol 2 note at the top) | `docs/poc-contract.md` |
| Milestone 1 and 2 background | `README.md`, `docs/historical-readme.md`, `docs/design.md` |
| Build ledger with every ruling (not in Git) | `.superpowers/sdd/2026-11-09-shoptalk-web-app/progress.md` |
| Codex review packages and mockups | `~/Developer/UID/shoptalk-codex-review/` (mockups in `mockups/`, also at https://shoptalk-mockups.vercel.app) |
