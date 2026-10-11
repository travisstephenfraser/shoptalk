# Delightfully.ai voice Q&A spike: milestone 2 built up to the split, waiting on people

_Last updated: 2026-10-11 10:04 PDT on Travis's laptop. Supersedes: none.
Audience: a teammate, or anyone cloning or forking the repo. Pick-up notes._

_This file keeps one name and is rewritten in place whenever the state changes. It is never appended to and never copied to a dated file._

## Pick up here

- **First action:** `git switch milestone-2 && .venv/bin/python -m evals.m2_check` (after the setup under Run). It should print `corpus: 131 chunks`, two tables, and four unticked boxes. Those four boxes are the work that is left.
- **Human-only steps,** all needed before milestone 2 can close:
  - Travis sends the group the brief and four questions on next steps (drafted 2026-10-11; not confirmed sent), and names the date by which teammate questions are due.
  - Someone supplies a word that picks 20 answer labels, and reads those 20.
  - Someone supplies a second word that locks the test set.
  - Someone checks 8 answers against the OSHA PDF.
  - Someone records 10 spoken questions.

  The plan names Travis for the last four; teammates can take any. [`how-to-help.md`](how-to-help.md) is the brief.

## What this is

A side experiment for CS 160 Team 20. A worker with busy hands asks a question aloud and gets a short answer drawn only from a shop's own documents. Milestone 2 builds a harder test than milestone 1 had: 131 passages and 175 questions, with 100 held back so that later tuning cannot fit the answers.

**Scope:** this repo only. Background and milestone 1 are in the README. The team's idea-selection documents live elsewhere.

## Status

- **Git:** two branches, both pushed with this update. `main` holds milestone 1 and the milestone 2 plan (HEAD `2ea63e6` before this update). `milestone-2` holds the milestone 2 work on top of it (HEAD `97181c4` before this update). The two branches carry identical copies of `README.md`, `CLAUDE.md` and everything in `docs/`. Uncommitted: clean.
- **This file:** tracked, on both branches, in a private repo. Anyone with access sees it.
- **Tests:** `.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -t .` on `milestone-2`: 160 tests, OK, 1 skipped (2026-10-11 10:04). The skipped test checks the lock, which does not exist yet. On `main`: 79 tests, OK.
- **Live surface:** none. Nothing is deployed.
- **Environment:** macOS, Python 3.14 in `.venv` (3.12 also works). Secrets live in `.env`, which git ignores; milestone 2 needs none. Not in git: `data/` (rebuilt on every run) and the build log under `.superpowers/` (its decisions are repeated below).

## Verify on pick-up

```bash
git switch milestone-2 && git log --oneline -1          # expect: a commit about the handoff, or later
shasum -a 256 corpus/sources/osha-shib-072606.pdf       # expect: e1d617cf6a59... (the file OSHA published)
.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -t . 2>&1 | tail -1
                                                        # expect: OK (skipped=1)
wc -l < evals/pool.jsonl                                # expect: 175, until the split is locked
.venv/bin/python -m evals.m2_check | sed -n '3p'        # expect: top 1 56/140 = 40%
```

All are read-only except `m2_check`, which rewrites `data/m2.db`. If `evals/pool.jsonl` is gone and `evals/split.lock.json` exists, the split has been locked since this was written: trust that, and fix this file.

## Dates and deadlines

- **About 2026-10-21:** the team picks its final idea (inferred from the course schedule; confirm). Whether the spike continues depends on it.
- **No date yet** for teammate questions. They must arrive before the lock, so the lock waits for that date.
- **Waiting since 2026-10-11:** the group's answers, the two words, the label check, the anchor check and the recordings.

## Shipped

On `milestone-2`:

- 131 passages in 16 documents: 15 invented, across two fictional vehicles, plus one real OSHA bulletin that a test holds equal to its source.
- A 175-question pool: 25 from milestone 1 and 150 new, 79 of them written blind by a local model that saw only titles and headings.
- The paraphrase rule, the salted split and the lock. The split and lock are code only; they have not been run.
- `evals/m2_check.py`, a free check: keyword difficulty, a hash-picked label sample, and what is still owed.
- 8 anchor questions on the OSHA bulletin, each with a quote and a page.

On both branches: this handoff, and the brief for teammates.

## Findings of record

Keyword search alone, on questions that have an answer, vehicle word removed:

| | Milestone 1 (20 questions, 41 passages) | Pool (140 questions, 131 passages) |
|---|---|---|
| Right passage is the top hit | 17 of 20 (85%) | 56 of 140 (40%) |
| Right passage is in the top 12 | 20 of 20 | 116 of 140 (83%) |
| Same, paraphrases only | | 43 of 63 (68%) |

- The classifier can only pick from the top 12, so about a third of paraphrases are lost before it runs. A single Claude prompt over the whole corpus has no such limit.
- The paraphrase rule is strict: 38 of 207 answerable blind questions pass it, and 7 of milestone 1's 10 paraphrases fail it.
- Milestone 1 (2026-10-08): the classifier picked right 19 of 20, and so did one Claude prompt over all 41 passages.
- No model has been run on the new questions.

## Key decisions (do not relitigate)

- **The split is salted with a word given after the questions are final,** because a split by question id alone lets the author work out the test set while writing.
- **Every question about one vehicle's document names the vehicle,** because nothing in the pipeline knows which car is in the bay. Unanswerable questions name one just as often, or the word itself would give the answer away.
- **The exempt word list is kept by hand and has no verbs,** because most part names appear only in passage text, and a word that is both a part and an action (`lift`, `bleed`) would let copied questions pass.
- **A question two jobs both answer has both passages as right** ("how do I check the level on the Larch": oil or transmission), because either is a right passage for the question as asked. About a dozen rows.
- **A blind question that repeats an earlier one in other words is a duplicate,** because near-copies on both sides of the split would leak.
- **The OSHA PDF is the copy fetched on 2026-10-09,** because the site refused a scripted download on 2026-10-11. Its hash is pinned in a test.
- **Shared docs are kept identical on both branches,** so merging `milestone-2` into `main` will not conflict on them. A docs change is committed on the branch and cherry-picked to `main`.

## Dead ends (do not retry)

- **More blind batches.** Three were run; the second and third mostly repeated the first (234 duplicates in 576 lines). The writer refuses a fourth.
- **Loosening the paraphrase rule or the exempt list to get more paraphrases.** That tunes the instrument to the result.
- **Plain `pdftotext` on the bulletin.** It interleaves the two columns. The stored text was extracted one column at a time.
- **`curl` against osha.gov.** HTTP 403.

## Next steps

1. **Group input.** Send the brief and the four questions; set the due date. Done when the group has answered whether to keep going.
2. **Teammate questions, if any arrive.** Add a writer label for them in `evals/questions.py` (`BY`) and to the quotas in `tests/test_sets.py`, then add the rows to `evals/pool.jsonl`. Done when the suite passes with them in. Must precede step 4.
3. **Label check.** `.venv/bin/python -m evals.m2_check --sample <word>`; record verdicts in `evals/label_check.json`, fix wrong labels in `evals/pool.jsonl`, commit. Done when `m2_check` ticks the first box.
4. **Lock.** `.venv/bin/python -m evals.split <second word>`, only after step 3 is committed. Done when it prints `locked:` with 100 test rows and the suite shows no skips.
5. **Anchor check.** Compare each row of `evals/anchor.jsonl` with `corpus/sources/osha-shib-072606.pdf`; add `checked_by` and `checked`. Done at `8 of 8`.
6. **Recordings.** Ten questions from `evals/spoken/TITLES.md`, plus `evals/spoken/manifest.jsonl`. Done at `10 of 10`.
7. **Write-up.** Task 11 of the plan: README and `CLAUDE.md`. Done when `m2_check` exits 0 and the README no longer calls milestone 2 a plan.

## Open questions

The four put to the group:

- Keep building now, pause until the final idea is chosen, or drop it?
- Who can spare 15 minutes to write questions, check labels or record audio?
- Should the next round go after the simplest thing that works for a demo, the safety angle (it cannot make up a number), or measure both first?
- Stay with the auto shop as the example, or switch to whichever group the team can interview and observe?

## Related records

- Plan: [`superpowers/plans/2026-10-09-milestone-2-corpus-and-question-sets.md`](superpowers/plans/2026-10-09-milestone-2-corpus-and-question-sets.md). Tasks 1 to 7 are done, 8 is half done, 9 and 10 wait on people, 11 is not started.
- Design: [`design.md`](design.md). Background: [`../README.md`](../README.md). Rules for AI coding sessions: `CLAUDE.md`.
- Brief for teammates: [`how-to-help.md`](how-to-help.md). The PDF of it is on Travis's laptop, not in the repo.
- The build log is in `.superpowers/`, which git ignores, so it exists only on Travis's laptop.

## Run / test / deploy

```bash
git clone git@github.com:travisstephenfraser/cs160-delightfully-ai.git
cd cs160-delightfully-ai && git switch milestone-2
python3 -m venv .venv                                   # Python 3.12 or newer; nothing to install
.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -t .
.venv/bin/python -m evals.m2_check                      # free: no model, no keys
```

Do not run `python -m evals.blind`, edit a blind question's text, change a milestone 1 corpus file, or change `evals/exempt.txt` to make a row pass. If you will write questions for the test set, do not open `corpus/` first. After the lock, do not open `evals/questions.test.jsonl` or the two `evals/blind_*.jsonl` files.

## Changelog

- 2026-10-11 09:50: rewritten to the handoff template; added verification commands, dead ends and the teammate brief.
- 2026-10-11 10:04: the group's four questions and the send-the-brief step added; teammate questions moved from parked to step 2; both branches pushed.
