# Voice Q&A backend: engineering spike

## Context

Ideas #20, #27 and #12 share one backend shape: a worker with busy hands asks a question aloud and gets a short answer drawn only from the shop's own documents. Travis drafted a six-step sequence for it. This spike builds the thinnest working version to answer four questions: can Jev pick the right passage, would type routing help or hurt, does the verifier catch bad answers, and how long does a question take.

**It is an engineering spike, not input to idea selection.** The course rubric picks ideas on user group, problem, interviews and a sketch. This feeds the "why AI could help" section and gives a head start if one of these ideas wins.

Decisions made by Travis: spike now; synthetic auto-shop corpus plus one real public safety document as an anchor; local Whisper plus Claude API; Jev (TypeSafe) for classify, pick and verify; new sibling repo; keyword shortlist that Jev picks from; one Jev request with the type filter measured offline; solo for now; and the four cuts listed under "Not in this spike".

## Where it lives

New repo at `~/Developer/UID/group-backend`. Local `git init` on `main`, no remote and no push until Travis says. `UID/group` stays documents-only.

## The live path

| # | Step | Who decides | Detail |
|---|---|---|---|
| 1 | Transcribe | whisper-server | ffmpeg to 16 kHz wav (file protocol only, 30 s cap), model loaded once, a short prompt of the top part names. The reply echoes what was heard. Empty transcript is ERROR. |
| 2 | Shortlist | code | SQLite FTS5 over doc title + heading + body. Tokens stripped to alphanumerics, quoted and joined with OR; stopwords dropped; aliases expanded (brake/break, caliper/caliber, 5w30). Top 12 across all types. No content-word match is NONE with no model call. |
| 3 | Classify and pick | Jev, one request | `type` (train, task, step, hazard, other), `passage` (choice over the shortlist plus `none`), `answerable` (yes/no: at least one passage answers the question). Both "I don't know" signals are asked every time; until dev settles which one gates, either triggers NONE. |
| 4 | Check the pick | code | Side, part and vehicle words in the question must appear in the picked chunk's title, front matter, heading or body, else NONE. Attach the hazard sections of that same document. |
| 5 | Answer | Claude Haiku 5.5, Citations on | Two sentences at most, numerals and units exactly as the passage writes them. Code prepends the source heading. **If Jev's type is hazard or the picked chunk is tagged hazard, skip this step and quote the passage word for word** (verdict QUOTED). |
| 6 | Verify | code, then Jev | Code: every sentence carries a citation, no spelled-out numbers, each number and unit appears in its cited text. Jev: one `supported` yes/no per sentence against its cited text, plus `responsive`. |

Verdicts: `PASS`, `RERUN_PASS`, `QUOTED`, `FAIL`, `NONE`, `ERROR`.

- **RERUN** regenerates once with the reasons attached. It does not re-retrieve, since the same question gives the same pick; that is a deliberate change from the draft's "return to step 3".
- **FAIL** (second failure): if `responsive` failed, reply as NONE; otherwise send the picked passage word for word, labelled unconfirmed, with its source. The eval counts that passage as a delivered answer.
- **ERROR** is any timeout, outage or malformed reply at a required step. It is never FAIL and never PASS.

Rules:

- **The verifier can only block** a generated answer; it never rescues one.
- **Warnings are delivered by code, word for word,** in a separate `warnings[]` field, in every verdict except NONE and ERROR.
- **Every Jev reply is validated before use:** expected questions present, probabilities finite and between 0 and 1, the choice is one of the options, the reply model equals the pin. Anything else is ERROR.
- **The type label has one live job,** the hazard quote rule. Its use as a search filter is measured offline.
- **Timeouts:** Jev 3 s with one retry on a temporary error, Claude 8 s, 12 s for the whole request.
- **Thresholds live in one hashed `config.json`,** with conservative defaults set before the first run.
- **One log row per request** in SQLite: heard text, probabilities, shortlist, pick, verdict, reasons, stage timings, and the prompt, config and corpus hashes.

`POST /ask` takes multipart audio or JSON `{"text": ...}` and returns `heard, type, verdict, answer, warnings[], sources[{doc, section, type, text}], timings_ms, request_id`.

Server: bind `127.0.0.1:5057` (5000 is held by AirPlay), debug off, 2 MB upload cap, a required custom header on POST, subprocess calls as argument lists with timeouts, temp files deleted in `finally`.

## Reuse

- `~/Developer/pepeclass/assign5-multiagent/pipeline/jev.py` (MIT, Travis's own): copy `Client`, the `Temporary / Fatal / Rejected` errors, `scrub`, `_shuffled`, `_tags` and the `jev-1.13.0` pin. Remove its imports of the review modules. New code, not reuse: the reply validator, the 3 s timeout and the single retry. Fix the limit comment: the docs give 64k per request and 32k for state plus the longest question.
- `pipeline/claude.py` there for the stdlib Messages pattern (its 180 s timeout does not carry over). Load the `claude-api` skill before writing the call: Citations request shape, and thinking set off for Haiku 5.5.
- `tests/test_jev_client.py` there for the fake-transport pattern.
- On this machine: `whisper-server`, `ffmpeg`, Homebrew Python 3.14.5 with FTS5. Missing: Flask, and the Whisper model file (148 MB data download with `curl -L -o`, needed only at the audio milestone).

## Layout

```
group-backend/
  app/        pipeline.py  jev.py  retrieve.py  answer.py  checks.py  db.py      (server.py, transcribe.py at milestone 6)
  prompts/    ask-v1.json  verify-v1.json  answer-v1.txt        config.json
  corpus/     synthetic job files and shop-wide files, plus 1 real public safety document
  evals/      questions.jsonl  planted_answers.jsonl  anchor.jsonl  spoken/  run.py
  static/     index.html  (milestone 6)
  tests/
  docs/design.md
  .env (mode 0600)  .env.example  .gitignore  requirements.txt  README.md  CLAUDE.md
```

Corpus format: one markdown file per job, one section per chunk, the type in the heading, the vehicle in the front matter. Synthetic files say so at the top, and every torque value in them is invented. The corpus deliberately includes confusers: front and rear versions of one job, two values in one section, and a "reverse steps 2 to 4" cross-reference.

The real document is a public-domain US government shop-safety publication, chosen with Travis at milestone 2 and stored with its URL and retrieval date. It is downloaded into its own empty directory and converted to text there.

## Build order

0. **Scaffold.** Repo, venv from `/opt/homebrew/bin/python3`, `.gitignore`, `.env` at mode 0600 (a separate TypeSafe key for this repo if the console allows, otherwise the two key lines copied without printing), this plan saved as `docs/design.md`.
1. **First signal: continue or stop.** Four job files including one front/rear pair, one shop-wide safety file, and 25 dev questions (paraphrases, a few confusers, a few unanswerable). Ingest, the shortlist, the Jev request and its validator, built test-first straight from this plan. Three numbers on the same rows: shortlist recall at 12, Jev's top pick, and the whole corpus in one Claude prompt. Costs pennies. **Travis decides here: continue, change the pick's shape, or stop.**
2. **Full corpus and question sets.** Only if milestone 1 says continue; the `writing-plans` task breakdown is written at this point. Travis records 10 spoken questions from the document titles only, before the full-corpus runs, and the anchor answers are fixed against the real document.
3. **Pick settled on dev:** passages as option text versus bare IDs with the passages in the state, and `none` versus `answerable`. Then the offline filter arm and the baselines.
4. **Answer, code checks, verify**, against planted defects on dev.
5. **Freeze, then one scoring session on test.** Travis grades. Stage timings from these text rows are reported here.
6. **Server, audio, test page.** Audio latency and the spoken set. Droppable if the idea loses.
7. **Write-up** in the README, labelled as a spike with one author and one rater.

## Measurement

Sets (milestone 2 onward):

- `questions.jsonl`, about 150 rows, split by hash into 50 dev and 100 test. Test strata: 40 paraphrases, 20 direct, 20 confusers, 20 unanswerable (off-topic, job absent, job present but detail absent).
- `planted_answers.jsonl`, about 40 rows: clean, wrong number, swapped number, spelled-out number, unsupported claim, answer supported by the wrong passage, and steering text.
- `anchor.jsonl`, about 8 questions on the real document, each answer checkable by a person against the source. This is the only known-answer anchor.
- `spoken/`, Travis's 10 recordings with the text he read, giving a count of part names and numbers that survive transcription.

Rules:

- **Dev and test are separate.** Thresholds and wording are tuned on dev. The config and prompt hashes are recorded at the freeze.
- **One scoring session on test.** Travis grades the first pass, named in advance. Pick accuracy alone is also run three times under each of two option orders; its range is reported, and a pick difference counts only if it exceeds that range.
- **Intervals, not pass bars.** Every rate carries a 95% interval. A stratum of 20 to 40 rows can tell 90% from 60% and cannot tell 80% from 70%; the write-up says so.
- **ERROR rows are retried once at the end of a run,** then counted, printed and excluded from every rate. A run with more than 2% ERROR rows is void.
- **A paraphrase may share with its gold chunk only words on an exempt list** (part names, side words, vehicle names, built from the corpus headings and front matter). The eval raises otherwise.
- **Other asserts that raise:** one type over 80% of a balanced set; `none` on no unanswerable row or on over half the answerable ones; the verifier passing every planted defect or failing every clean answer; zero rows scored. Skipped rows are printed by class first.

What gets reported:

- **Headline, three numbers together:** the share of answerable test rows that got an answer (coverage, by stratum); of those answers, the share Travis grades wrong, with generated answers and quoted passages shown apart; and the share of unanswerable rows that got an answer anyway.
- Every miss attributed to a stage: shortlist, pick, code check, answer, verify. Shortlist recall by stratum.
- Pick accuracy at top 1 (top 3 as a metric only), and the type confusion matrix.
- **The filter, offline:** pick accuracy with a hard type filter on authored tags, and the share of rows it changes. Tags assigned by Jev are tried only if the authored-tag arm shows the filter helps.
- **Baselines on the same rows:** keyword top 1 alone; and the whole corpus in one Claude prompt with Citations on, scored both as a pick (its cited chunk) and as a graded answer.
- Planted defects caught, by kind and by mechanism (code or Jev), and clean answers wrongly blocked.
- Stage timings on text rows; audio latency (cold and warm apart, machine and network named) if milestone 6 is built.

Known limits, stated in the write-up:

- One author wrote the corpus, the questions and the planted defects, and one person grades.
- At about 130 chunks a type filter cannot save tokens or time. The offline arm shows only whether it helps or hurts accuracy.
- Nothing after the pick has a reference beyond the picked passage. The pick check and the spoken source heading narrow this; they do not close it.
- A shop-wide warning reaches the user only if it is the picked passage.
- Jev can be steered by text in its input. The planted steering rows measure this; nothing defends against it.
- Results on a synthetic corpus and one clean voice do not transfer to real manuals or a noisy shop.

Expected spend: a few cents of Jev and well under a dollar of Claude.

## Not in this spike

Cut after the second review: a startup canary, a start-of-request log row, tests for every error path, front-matter links from jobs to shop-wide safety files, noise repeats on metrics other than pick accuracy, and a task breakdown before the first signal.

Never in scope: session state for "what's the next step", spoken replies, login, hosting, more real documents, other languages, embeddings, re-retrieval after a failed answer, attaching neighbouring steps, and the capture half of idea #20.

Only corpus text and the team's own typed or transcribed questions leave the machine; audio stays local. Sending real shop documents or workers' voices to TypeSafe or Anthropic is a separate decision for the team.

## Verification

- `pytest` runs offline against fakes: ingest, query building (including `what's`, `lock-out`, `5W-30`), the reply validator, verdict logic, the number check.
- Milestone 1: `python -m evals.run --first-signal` prints the three numbers on the 25 rows.
- Later: `python -m evals.run --split dev` prints the table with intervals and raises on any assert. `--split test` is run in one session, after the freeze.
- Milestone 6: `curl -s 127.0.0.1:5057/ask -H 'content-type: application/json' -H 'x-requested-by: test' -d '{"text":"what is the torque on the front caliper bracket bolts"}'` returns PASS with a source and warnings. An off-corpus question returns NONE, a hazard question QUOTED, and an unset TypeSafe key ERROR. Then `say -o q.aiff "..."` with a multipart post, then the test page with a real spoken question.

## Review record (2026-10-08)

- **Round one:** three lens reviewers (measurement, verifier and failure paths, retrieval and API fit) and a local Gemma 4 read, then two skeptics who tested 40 claims against the plan, the code and the vendor docs: 25 confirmed, 11 partly, 3 refuted, 1 split.
- **Round two, lighter:** one fresh reviewer on proportionality and internal consistency, and a second Gemma read. No skeptic stage; the plan's author checked each quoted line and decided what to accept, and Travis chose the cuts.
- **Limit:** every reviewer and skeptic except Gemma is the same model family as the plan's author, and Gemma's reads were the weakest. The review is not architecturally independent.

## After the build

- Add a pointer to the new repo in `UID/group/CLAUDE.md`.
- `/wiki-update`: the pick results on the vault's Jev page, plus two corrections the review found there. The "70 to 500 ms documented" latency is not in the vendor docs (they say about 100 ms for most queries), and the token limit is 64k per request.
