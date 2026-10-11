# Delightfully.ai voice Q&A spike: milestone 2 built up to the split, waiting on people

_Last updated: 2026-10-11 09:50 PDT on Travis's laptop. Supersedes: none.
Audience: a teammate, or anyone cloning or forking the repo. Pick-up notes._

_This file keeps one name and is rewritten in place whenever the state changes. It is never appended to and never copied to a dated file._

## Pick up here

- **First action:** `git switch milestone-2 && .venv/bin/python -m evals.m2_check` (after the setup under Run). It should print `corpus: 131 chunks`, two tables, and four unticked boxes. Those four boxes are the work that is left.
- **Human-only steps,** all needed before milestone 2 can close:
  - Someone supplies a word that picks 20 answer labels, and reads those 20.
  - Someone supplies a second word that locks the test set.
  - Someone checks 8 answers against the OSHA PDF.
  - Someone records 10 spoken questions.

  The plan names Travis for all four. Teammates can take any of them; [`how-to-help.md`](how-to-help.md) is the one-page brief.

## What this is

A side experiment for CS 160 Team 20. A worker with busy hands asks a question aloud and gets a short answer drawn only from a shop's own documents. Milestone 1 showed the plumbing works on 25 easy questions. Milestone 2 builds a harder, larger test: 131 passages and 175 questions, with 100 questions held back so that later tuning cannot fit the answers.

**Scope:** this covers the `group-backend` repo only. The README has the background and milestone 1's results. The team's idea-selection documents live elsewhere and are not affected by any of this.

## Status

- **Git:** two branches, both level with GitHub when this was written. `main` holds milestone 1 and the milestone 2 plan. `milestone-2` holds the milestone 2 work, 14 commits ahead of where it left `main`; its HEAD was `e451372` before this update. Uncommitted: clean.
- **This file:** tracked, on both branches, in a private repo. Anyone with access sees it.
- **Tests:** `.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -t .` on `milestone-2`: 160 tests, OK, 1 skipped (2026-10-11). The skipped test checks the lock, which does not exist yet. On `main`: 79 tests, OK.
- **Live surface:** none. Nothing is deployed.
- **Environment:** macOS, Python 3.14 in `.venv` (3.12 also works). Secrets live in `.env`, which git ignores; milestone 2 needs none. Data not in git: `data/` (rebuilt on every run) and the build log under `.superpowers/` (its decisions are repeated below).

## Verify on pick-up

```bash
git switch milestone-2 && git log --oneline -1          # expect: a commit about the handoff or later
shasum -a 256 corpus/sources/osha-shib-072606.pdf       # expect: e1d617cf6a59... (the file OSHA published)
.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -t . 2>&1 | tail -1
                                                        # expect: OK (skipped=1)
wc -l < evals/pool.jsonl                                # expect: 175, until the split is locked
.venv/bin/python -m evals.m2_check | sed -n '3p'        # expect: top 1 56/140 = 40%
```

All five are read-only except `m2_check`, which rewrites `data/m2.db`. If `evals/pool.jsonl` is gone and `evals/split.lock.json` exists, the split has been locked since this was written: trust that, and fix this file.

## Dates and deadlines

- **About 2026-10-21:** the team picks its final idea (inferred from the course schedule; confirm). Whether the spike continues depends on it.
- **Waiting since 2026-10-11:** the two words, the label check, the anchor check and the recordings.

## Shipped

On `milestone-2`:

- 131 passages in 16 documents: 15 invented, across two fictional vehicles, plus one real OSHA bulletin held equal to its source word for word by a test.
- A 175-question pool: 25 from milestone 1 and 150 new. 79 of the new ones were written blind by a local model that saw only titles and headings.
- A rule that decides whether a question is a true paraphrase, a split that nobody can predict, and a lock for the test set. The split and lock are code only; they have not been run.
- A free check, `evals/m2_check.py`: how hard the questions are for keyword search, a hash-picked label sample, and what is still owed.
- 8 anchor questions on the OSHA bulletin, each with a quote and a page.

## Findings of record

Keyword search alone, on questions that have an answer, vehicle word removed:

| | Milestone 1 (20 questions, 41 passages) | Pool (140 questions, 131 passages) |
|---|---|---|
| Right passage is the top hit | 17 of 20 (85%) | 56 of 140 (40%) |
| Right passage is in the top 12 | 20 of 20 | 116 of 140 (83%) |
| Same, paraphrases only | | 43 of 63 (68%) in the top 12 |

- The classifier can only pick from the top 12, so about a third of paraphrases are lost before it runs. A single Claude prompt over the whole corpus has no such limit.
- The paraphrase rule is strict: 38 of 207 answerable blind questions pass it, and 7 of milestone 1's 10 paraphrases fail it.
- Milestone 1 (2026-10-08, 25 questions): the classifier picked right 19 of 20, and one Claude prompt over all 41 passages did as well. Details in the README.
- No model has been run on the new questions yet.

## Key decisions (do not relitigate)

- **The split is salted with a word given after the questions are final,** because a split by question id alone lets the author work out the test set while writing.
- **Every question about one vehicle's document names the vehicle,** because nothing in the pipeline knows which car is in the bay. Unanswerable questions name one just as often, or the word itself would give the answer away.
- **The exempt word list is kept by hand and has no verbs,** because most part names appear only in passage text, and a word that is both a part and an action (`lift`, `bleed`) would let copied questions pass.
- **A question two jobs both answer has both passages as right** ("how do I check the level on the Larch": oil or transmission). About a dozen rows; if too generous, they are easier than they should be.
- **A blind question that repeats an earlier one in other words is a duplicate,** because near-copies on both sides of the split would leak.
- **The OSHA PDF is the copy fetched on 2026-10-09,** because the site refused a scripted download on 2026-10-11. Its hash is pinned in a test.
- **Planted bad answers wait for milestone 4,** because their shape depends on the answer step.

## Dead ends (do not retry)

- **More blind batches.** Three were run; the second and third mostly repeated the first (234 duplicates in 576 lines). The writer refuses a fourth.
- **Loosening the paraphrase rule or the exempt list to get more paraphrases.** That tunes the instrument to the result.
- **Plain `pdftotext` on the bulletin.** It interleaves the two columns. The stored text was extracted one column at a time.
- **`curl` against osha.gov.** HTTP 403.

## Next steps

1. **Label check.** `.venv/bin/python -m evals.m2_check --sample <word>`; record verdicts in `evals/label_check.json`, fix wrong labels in `evals/pool.jsonl`, commit. Done when `m2_check` ticks the first box.
2. **Lock.** `.venv/bin/python -m evals.split <second word>`, only after step 1 is committed. Done when it prints `locked: 75 dev rows, 100 test rows` and the suite shows no skips.
3. **Anchor check.** Compare each row of `evals/anchor.jsonl` with `corpus/sources/osha-shib-072606.pdf`; add `checked_by` and `checked`. Done at `8 of 8`.
4. **Recordings.** Ten questions from `evals/spoken/TITLES.md`, plus `evals/spoken/manifest.jsonl`. Done at `10 of 10`.
5. **Write-up.** Task 11 of the plan: README and `CLAUDE.md`. Done when `m2_check` exits 0 and the README no longer calls milestone 2 a plan.
6. **Parked: teammate-written questions.** They need one more writer label in `evals/questions.py` and must go in before step 2.

## Open questions

- Does the spike get more time before the final idea is chosen?
- Will teammates write questions, check labels or record audio? The one-page brief for them is [`how-to-help.md`](how-to-help.md).
- Should milestone 3 favour the classifier pipeline, which cannot invent a number, or a single prompt over all the documents if it proves as accurate?

## Related records

- Plan: [`superpowers/plans/2026-10-09-milestone-2-corpus-and-question-sets.md`](superpowers/plans/2026-10-09-milestone-2-corpus-and-question-sets.md). Tasks 1 to 7 are done, 8 is half done, 9 and 10 wait on people, 11 is not started.
- Design: [`design.md`](design.md). Background and milestone 1: [`../README.md`](../README.md).
- Brief for teammates: [`how-to-help.md`](how-to-help.md).
- Rules for AI coding sessions: `CLAUDE.md`.
- The build log is in `.superpowers/`, which git ignores. It exists only on Travis's laptop.

## Run / test / deploy

```bash
git clone git@github.com:travisstephenfraser/cs160-delightfully-ai.git
cd cs160-delightfully-ai && git switch milestone-2
python3 -m venv .venv                                   # Python 3.12 or newer; nothing to install
.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -t .
.venv/bin/python -m evals.m2_check                      # free: no model, no keys
```

Do not run `python -m evals.blind`, edit a blind question's text, change a milestone 1 corpus file, or change `evals/exempt.txt` to make a row pass. After the lock, do not open `evals/questions.test.jsonl`, `evals/blind_raw.jsonl` or `evals/blind_labels.jsonl`. No deploy exists.

## Changelog

- 2026-10-11 09:50: rewritten to the handoff template; added verification commands, dead ends and the teammate brief.
