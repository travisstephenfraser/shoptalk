# Handoff

**Written 2026-10-11. This file is replaced whole each time the state changes; it is never appended to.** If the date above is old, check `git log` before trusting it.

## Where things stand

Milestone 2 is about four fifths built and has stopped at a point that needs people, not code.

- **`main`** holds milestone 1 (done), the README, and the milestone 2 plan.
- **`milestone-2`** holds the milestone 2 work on top of `main`, with all tests passing. This is the branch to pick up.

The plan is [`superpowers/plans/2026-10-09-milestone-2-corpus-and-question-sets.md`](superpowers/plans/2026-10-09-milestone-2-corpus-and-question-sets.md). It has 11 tasks. Read its first two pages before changing anything; the README's [Next: milestone 2](../README.md#next-milestone-2) section is the short version.

| Task | What | State |
|---|---|---|
| 1 | Ten more invented documents, a second vehicle | Done |
| 2 | One real document (an OSHA bulletin), checked word for word against its source | Done |
| 3 | Question rows and their checker | Done |
| 4 | The paraphrase rule and its exempt word list | Done |
| 5 | The split and its lock (code only) | Done |
| 6 | The blind question writer; three batches run | Done |
| 7 | The question pool: 175 rows | Done |
| 8 | Difficulty check, label check, then the lock | **Stopped here.** The check tool is built and has been run on the pool. The label check and the lock have not happened |
| 9 | Eight anchor questions on the OSHA bulletin | Rows written. **No person has checked them against the PDF yet** |
| 10 | Ten spoken questions | Title sheet written. **Nothing recorded yet** |
| 11 | Write-up in the README and `CLAUDE.md` | Not started. The README still describes milestone 2 as a plan |

## Pick it up

```bash
git clone git@github.com:travisstephenfraser/cs160-delightfully-ai.git
cd cs160-delightfully-ai
git switch milestone-2
python3 --version                 # 3.12 or newer
python3 -m venv .venv

.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -t .
.venv/bin/python -m evals.m2_check
```

The first command should end `Ran 160 tests` and `OK (skipped=1)`. The one skipped test checks the lock, which does not exist yet. The second is free (no model, no keys): it prints how hard the question pool is for keyword search alone, then four unticked boxes, and exits 1 because those boxes are still open.

Milestone 2 needs no API keys and spends nothing. You do not need LM Studio, `pdftotext` or the OSHA website: the blind questions, the extracted text and the PDF are already in the repo.

## What happens next, in order

These are Task 8 Steps 7 to 9, then Tasks 9 to 11. The plan has the detail.

1. **Someone gives a word. Any word.** It picks 20 new questions by hash, so nobody chooses which labels get checked.
   ```bash
   .venv/bin/python -m evals.m2_check --sample <word>
   ```
   Read each question and the passages printed under it. A row is wrong if a passage does not answer the question, or if another passage obviously should be there. Record the verdicts as given, before any fix, in `evals/label_check.json` (the plan shows the shape), fix the wrong labels in `evals/pool.jsonl`, and commit both. The person who checked makes that commit.
2. **Someone gives a second, different word.** It decides which 100 questions are held back as the test set. Give it only after step 1 is committed.
   ```bash
   .venv/bin/python -m evals.split <second word>
   ```
   This writes `evals/questions.dev.jsonl`, `evals/questions.test.jsonl` and `evals/split.lock.json`, and removes `evals/pool.jsonl`. It runs once. Put the `lock sha256` it prints in the commit message.
3. **Check the eight anchor answers** in `evals/anchor.jsonl` against `corpus/sources/osha-shib-072606.pdf`: go to the row's page, find the quote, confirm the answer is what the bulletin says. Add `"checked_by"` and `"checked"` to each row that holds.
4. **Record ten spoken questions** after reading only `evals/spoken/TITLES.md`. Audio stays on the recorder's machine; git ignores it.
5. **Task 11:** rewrite the README's milestone 2 section with what was built, and update `CLAUDE.md`.

The plan names Travis for steps 1 to 4. A second person on any of them is better than one: it turns one opinion into a measured agreement.

## What the pool shows so far

Keyword search alone, on the 140 questions in the pool that have an answer, with the vehicle word taken out of each question:

| | Milestone 1 (20 questions, 41 passages) | Pool (140 questions, 131 passages) |
|---|---|---|
| Right passage is the top keyword hit | 17 of 20 (85%) | 56 of 140 (40%) |
| Right passage is in the top 12 | 20 of 20 | 116 of 140 (83%) |

- **The set is much harder than milestone 1's,** which was the point.
- **The keyword shortlist is now the weak link.** For paraphrases the right passage reaches the top 12 only 68% of the time (43 of 63), and Jev can only pick from that shortlist. A single Claude prompt over the whole corpus has no such limit. That comparison opens milestone 3.
- **The paraphrase rule is strict.** Of 207 blind questions that have an answer, 38 share no plain word with their answer passage. It also reclassified 7 of milestone 1's 10 paraphrases as direct questions.

These are keyword numbers, not pipeline results. No model has been run on the new set.

## Rules that are easy to break

- **Do not edit a blind question's text.** Rows marked `"by": "blind"` are the local model's words, with at most ` on the tarn` or ` on the larch` added. A test fails if one changes.
- **Do not run `python -m evals.blind` again.** Three batches are written and the plan allows no more. It refuses anyway.
- **Do not change `evals/exempt.txt` to make a row pass.** The lock will hash it.
- **Do not change the five milestone 1 corpus files.** A test pins them by hash. After the lock, no corpus file may change at all.
- **After the lock, do not open, print or search** `evals/questions.test.jsonl`, `evals/blind_raw.jsonl` or `evals/blind_labels.jsonl`. Get questions only through `split.load("dev")`.
- **Every value in the invented documents is invented.** Do not quote a torque from them as real. The OSHA bulletin is real.
- **Fix the `.md`, never the `.txt`,** if the real-document test fails.

## Decisions made while building

The build log that recorded these lives in a folder git ignores, so they are repeated here.

- **The OSHA site refused a scripted download on 2026-10-11** (HTTP 403). The PDF in the repo is the copy fetched on 2026-10-09; its hash matches the one every line number was checked against.
- **A question two jobs both answer has both passages as right.** "How do I check the level on the larch" fits the oil change and the transmission service. About a dozen blind rows are labelled this way. If that is too generous, those rows are easier than they should be.
- **A blind question that repeats an earlier one in other words was dropped as a duplicate:** 234 of 576 lines, mostly from the second and third batches.
- **20 blind questions were dropped as impossible to label** ("is this stuff dangerous on my skin", with no way to tell which fluid), and 1 as not a question.
- **Four of 26 hand-written paraphrases were cut** to reach the quota of 22. Which four was the author's choice.
- **The anchor rows were written before the lock,** out of the plan's order, because they do not depend on the split.

All labels were written by the same model family that wrote the corpus. The 20-row check in step 1 is the only outside look at them, and 20 rows give a wide interval.

## Still open for the team

- Whether this spike gets more time before the team's final idea is chosen.
- Whether teammates write questions blind, from the title sheet, before the split is locked. A person's questions are better than a model's, and the plan would need one more writer label to count them apart.
- What milestone 3 should favour: the pipeline with a classifier that cannot invent a number, or a single prompt over all the documents if it turns out simpler and as accurate.

## If you fork this

- The repo is private, so you need access from Travis. The code is MIT licensed.
- Keys for the paid runs (TypeSafe and Anthropic) are not in the repo. Copy `.env.example` to `.env` and add your own. Nothing in milestone 2 needs them.
- `CLAUDE.md` holds the working rules for AI coding sessions here, including this one: replace this handoff whenever the state changes.
