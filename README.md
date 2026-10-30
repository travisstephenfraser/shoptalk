# Delightfully.ai: voice Q&A backend spike

## Current local desktop POC backend (verified 2026-10-29, `uv-fastapi`)

The original Opus fixes are preserved in backend commit **`1267f61`** and desktop
**`f7aa167`**. Native GPT-6.1-sol independent source review subsequently completed
with **BLOCK**: valid mid-token citation ranges still bypassed the numeric gate,
and desktop README named superseded artifact hashes. The user requested fixes;
the bounded **user-requested local follow-up commit** now checks complete full-source
tokens, with the desktop README corrected in sibling commit `deab74f`. Fresh
pre-commit offline verification: **198 backend tests (21.261 s, no skips)**;
focused tests and configured Python diagnostics also pass.
No new independent acceptance is claimed.

Complete immutable **application r9** remains the prior verified artifact integrated
in the desktop package; **it does not contain this citation-boundary follow-up**.
Neither artifact was rebuilt or changed. Protocol-v1 fields, exact model profiles
and research material are unchanged. Prior desktop/native/extracted-package checks
remain historical evidence, not verification of the new backend source. Exact
review findings, commands, artifact identities and external gates:
[`docs/verification.md`](docs/verification.md).

Implemented: locked uv dependencies; authenticated loopback sidecar; real SQLite
FTS5 → validated Jev pick → verbatim hazard/whole-job quote or cited generation →
deterministic/semantic checks; lazy local CPU base.en WAV transcription; bounded
single-operation cancellation/deadlines; privacy-safe metadata-only logs. **No
runtime fake provider/fallback. All corpus values are invented**, not maintenance
guidance or safety certification.

- Contract/types: [`docs/poc-contract.md`](docs/poc-contract.md), `app/schemas.py`
  (unchanged wire authority).
- Current resume/permissions and original research gates: [`docs/HANDOFF.md`](docs/HANDOFF.md).
- Complete r9 manifest:
  `/home/ktsg/.local/share/delightfully-poc/artifacts/backend-application-linux-x86_64-r9/manifest.json`.

```bash
uv sync --locked --python /home/ktsg/.local/share/uv/python/cpython-3.13-linux-x86_64-gnu/bin/python3.13 --group build
uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t .
# Use a NEW outside-checkout output revision, never overwrite r9 or older bundles:
uv run --locked --group build python scripts/package_backend.py --output /absolute/new/output
```

Launch through the desktop host/private stdin bootstrap, with an explicit writable
`--data-dir` and optional absolute `--model-path`. Copy the **whole onedir** including
`_internal/`, never the executable alone. Resources are cwd-independent and can be
read-only; models, index and logs remain outside the install. Missing voice setup
leaves typed entry usable. Transcription requires review/edit then a separate Ask.

### Corrected conservative behavior

Numeric checking now compares complete numbers/identifiers (`4.4`, `5W-30`, `M12`),
not decimal/code fragments. Tokens are parsed in the **full original source**;
a supporting citation must cover the complete atom and any claimed unit, so slicing
inside `4.4`, `M12` or `ft-lb` cannot create a shorter matching value. Each contributing
native block must supply its own supporting citation. Unsupported Unicode/fraction forms, uncovered digits and
spelled quantities/multipliers/ordinals block; newline/list/semicolon claims count
against the two-claim limit. These finite conservative rules can refuse valid
paraphrases/formatting; they are not comprehensive language or safety recognition.
Validated required citation fields alone reach the wire; extra provider metadata
cannot turn a checked answer into a wire validation failure.

Jev's per-attempt ceiling can trigger exactly one temporary retry within the same
12-second budget. True cancellation/deadline/invalid replies do not retry into
success; every submitted attempt retains known-or-null usage. HTTP-200 empty usage
means zero vendor attempts, regardless of verdict. Hazard typing no longer bypasses
ambiguity for procedural chunks. Shop-wide metadata and “the/my sedan” avoid false
foreign-vehicle mismatches; actual foreign/side and positive whole-job binding
checks remain. A valid exact generated NONE returns NONE, not FAIL quotation.

Result/log finalization shares the service cancellation lock: accepted cancellation
cannot deliver/log PASS. New cancellation after final commit returns false;
previously accepted cancellation stays true. Unknown UUID reservations remain
1024 unmatched/session-only/no expiry or eviction. The lease remains busy for late
workers; cancelling cannot refund submitted calls. Index identity includes corpus
hash plus parser/schema version, rebuilding only the owned index. Authenticated
404/405 use the sanitized envelope. Leaving dotenv unselected (`None`) is allowed; **an explicitly
selected missing/unreadable dotenv now fails safely**, rather than being ignored.

### Provider configuration / external gates

Session overrides > environment > explicit `--dotenv` > defaults. No implicit cwd
search, frontend key persistence, secret argv or raw question/draft/audio logging.
Never read/print development `.env`; use `.env.example` for names. Explicit choices:

| Stage | Provider | Request model | Expected served model |
| --- | --- | --- | --- |
| Pick/verify | `typesafe` (default) | `jev-1.13.0` | `jev-1.13.0` |
| Pick/verify | `openrouter` | `typesafe/jev-1.13` | `typesafe/jev-1.13-20260917` |
| Generate | `anthropic` (default) | `claude-haiku-5-5` | `claude-haiku-5-5` |
| Generate | `openrouter` | `anthropic/claude-haiku-5.5` | `anthropic/claude-haiku-5.5` |

Set `JEV_PROVIDER=typesafe|openrouter`, `CLAUDE_PROVIDER=anthropic|openrouter`, and
the selected key. A key alone never switches providers. Direct Jev stays pinned;
all replies pass exact-model/probability validation before interpretation.
OpenRouter uses native citations/Anthropic-only routing, no fallback or ID
normalization. The selected Haiku alias is deliberately mutable, not the previously
rejected dated profile or an automatic substitution.

**Zero new application/vendor calls/evals** in this fix pass. Historical spending
remains USD **0.000413734 / six attempts / USD 0.06 reservation**; paid calls stay
stopped. Historical exact OpenRouter Jev/NONE/hazard evidence does not establish
live generated PASS: the prior normal run returned FAIL and never reached the
verifier. Its historical cause remains unknown; offline fixes do not close it.

R9 read-only outside-checkout/empty-key smokes and approved-model **synthetic PCM**
cold/warm non-speech rejection pass with ready-only stdout. This is Linux headless
backend evidence, not speech accuracy. Supervisor also verified the complete r9
read-only desktop extraction, including real compiled Rust-host model/no-model
lifecycle and ready-only stdout. No physical GUI,
Tauri IPC, mic/human-speech, macOS/Metal, other-Linux portability, live compatibility,
legal/release or human research acceptance is claimed. Original synthetic/small/
single-author research results below remain historical and unchanged.

### Historical milestone-1 README (retained below)

**The remainder is the original milestone-1/2 record, not a current implementation
inventory or current setup guide.** Its “no server/audio” wording, 79-test result,
stdlib-only/requirements.txt setup and milestone statuses describe the earlier
spike. Historical results and their synthetic/small/single-author limitations are
preserved, not rerun or revised by the POC foundation work.

**A worker with busy hands asks a question aloud and gets a short answer drawn only from the shop's own documents.**

This repo is an engineering spike for CS 160 Team 20 (Delightfully.ai). It tests whether the
backend behind three of our brainstorm ideas could work, using an auto repair shop as the example
setting: *Voice-to-Training Notes* (#20), *Natural-Language Technical Publication Assistant* (#27)
and *Glance-and-Go Instructions* (#12). Those numbers are from the team doc as exported on
2026-10-07 and move between versions, so go by the names. Two ideas shaped the build. First, the
model that decides which passage answers a question is a classifier that cannot write text, so it
cannot make up a torque value. Second, every number is measured beside a simpler baseline that
could make the whole pipeline unnecessary. One property is enforced in code: every reply from the
classifier passes a validator before anything reads it, and a reply that fails is counted as an
error, never as a hit or a miss. Switching that validator off fails 7 tests
([Tests](#tests)).

**Status: milestones 0 and 1 are done (2026-10-08). Milestone 2 is being built on the
`milestone-2` branch and is not finished (2026-10-11); `main` holds milestone 1 and the milestone 2
plan. There is no demo, no server and no audio yet.** What runs today is a test suite and one small
paid measurement.

**Picking this up? Read [`docs/HANDOFF.md`](docs/HANDOFF.md) first.** It says where the work
stopped, what to run, and what happens next.
[Next: milestone 2](#next-milestone-2) describes what the milestone sets out to build.

The code was written with Claude Code, an AI coding assistant, under Travis's direction; the
commit trailers say so. `CLAUDE.md` holds the working rules for AI coding sessions in this repo.

**Runs locally only. Nothing is deployed.**

```
Search     SQLite FTS5 keyword index (Python standard library)
Decide     Jev 1.13.0 from TypeSafe, version pinned
Answer     Claude Haiku 5.5 with Citations (baseline arm only, so far)
Tests      79 automated, all offline, 0 skipped
Checked    2026-10-08, from a fresh clone on Python 3.12 and 3.14
```

---

## Contents

- [What this is, and what it is not](#what-this-is-and-what-it-is-not)
- [One question, start to finish](#one-question-start-to-finish)
- [What exists today](#what-exists-today)
- [Milestone 1 results](#milestone-1-results)
- [Next: milestone 2](#next-milestone-2)
- [Technology stack and why](#technology-stack-and-why)
- [Architecture](#architecture)
- [Data formats](#data-formats)
- [Secrets, and what leaves your machine](#secrets-and-what-leaves-your-machine)
- [Local setup](#local-setup)
- [Environment variables](#environment-variables)
- [Tests](#tests)
- [Cost](#cost)
- [Known limitations and what I would do next](#known-limitations-and-what-i-would-do-next)
- [Terms](#terms)
- [License](#license)
- [Contributing](#contributing)

## What this is, and what it is not

- **It is a spike.** A small build to answer four engineering questions: can the classifier pick
  the right passage, would sorting questions by type help or hurt, can a verifier catch bad
  answers, and how long does a question take.
- **It is not input to idea selection.** The course picks ideas on user group, problem,
  interviews and a sketch. This feeds the "why AI could help" part of the writeup and gives a
  head start if one of the three ideas wins.
- **It is not a demo.** There is no screen, no microphone and no server. Those come at
  milestone 6, and only if the idea survives.
- **The shop documents are invented.** The corpus describes a fictional car, the "Tarn sedan".
  Every torque value and thickness in it is made up, and each file says so at the top. Do not
  use any of it for real work.
- **The full plan is in [`docs/design.md`](docs/design.md),** with the record of two review
  rounds. This README describes what was built; where the two differ, see
  [Where the code differs from the plan](#where-the-code-differs-from-the-plan).

## One question, start to finish

One row from the milestone 1 run, with the values the run recorded. The question is a *confuser*:
the front and rear brake jobs both have a piston step, and the two steps say opposite things.

> **"do i press the rear piston straight back"**

| # | Step | What happened | Built? |
|---|---|---|---|
| 1 | Transcribe | The question arrived as typed text. Speech to text is planned. | No |
| 2 | Shortlist | Code dropped the filler words and searched for `"press" OR "rear" OR "piston" OR "straight" OR "back"`. 11 passages matched. Ranked first: `front-brake-pads#5`, "4. Press the piston back", which is the wrong job. Ranked second: `rear-brake-pads#5`, "4. Wind the piston back", which is the right one. | Yes |
| 3 | Classify and pick | Two requests to Jev, one per request shape, 114 ms and 127 ms. Both labelled the type `step` and picked `rear-brake-pads#5`, at probability 0.98 and 0.99, with `none` at 0.00. "Does any passage answer this?", asked in one shape only: 0.98. | Yes |
| 4 | Check the pick | Code would confirm that "rear" appears in the picked passage. | No |
| 5 | Answer | Not built for a picked passage. The baseline arm, which hands Claude the whole corpus, answered in 1,127 ms and cited `rear-brake-pads#5`: "No. Turn the rear caliper piston clockwise with the wind-back tool while pushing lightly. Do not press it straight back; that damages the parking brake adjuster." | Baseline only |
| 6 | Verify | Code checks, then Jev checks each sentence against the passage it cites. | No |

Keyword search alone would have returned the front brake passage. That is the gap step 3 is
there to close.

A question with no answer goes the other way. For "what's the torque for the spark plugs", 11
passages matched on words such as *torque*, Jev chose `none` at probability 1.00 in one request
shape and 0.90 in the other, the "does any passage answer this" value was 0.05, and the Claude
baseline replied `NONE`. For "what's the
weather going to be tomorrow", no passage shared a content word with the question, so the code
returned nothing and no model was called.

## What exists today

| Piece | File | What it does |
|---|---|---|
| Synthetic corpus | `corpus/*.md` | 5 files, 41 passages: front brake pads, rear brake pads, oil change, battery replacement, shop safety |
| Ingest | `app/db.py` | Splits each file into typed passages and builds a SQLite full-text index. Raises on a heading with no type or a file with no title |
| Keyword shortlist | `app/retrieve.py` | Turns a spoken-style question into a safe search and returns the best 12 passages. Handles misheard words such as *break* for *brake* |
| Jev client | `app/jev.py` | Builds one request that labels the question's type and picks a passage, in two request shapes. Validates every reply. Retries once on a temporary failure |
| Claude client | `app/claude.py` | Sends passages as citable documents and returns the answer with its citations. Treats a refusal or a cut-off answer as a failure |
| Scoring | `evals/score.py` | A 95% interval for every rate, and the mapping from a model's reply to a passage id |
| First-signal eval | `evals/first_signal.py`, `evals/first_signal.jsonl` | 25 questions, three arms on the same rows, a check that refuses a run where an arm gave one answer for every row |
| Prompts | `prompts/ask-v1.json`, `prompts/baseline-v1.txt` | The wording sent to Jev and to Claude, kept out of the code |
| Recorded results | `docs/results/` | Every row of the 2026-10-08 run, and the printed summary |

Not built yet: the answer step for a picked passage, the pick check, the verifier, the hazard
rule, the server, speech to text, and the test page.

## Milestone 1 results

Milestone 1 asked one question before any more building: is the pick good enough to continue,
and does a simpler design already do as well? The run was 25 questions over the 41-passage
synthetic corpus on 2026-10-08.

The questions: 10 paraphrases (asked in different words than the document uses), 5 direct, 5
confusers (a near-identical passage exists for a different job) and 5 unanswerable. 20 have an
answer in the corpus and 5 do not.

| Arm | Right | 95% interval |
|---|---|---|
| Keyword shortlist contains the right passage (top 12) | 20 of 20 | 84 to 100 |
| Keyword search alone, top result | 17 of 20 | 64 to 95 |
| Jev's pick, passages sent as option text | 19 of 20 | 76 to 99 |
| Jev's pick, passages sent in the state | 19 of 20 | 76 to 99 |
| Whole corpus in one Claude prompt, no retrieval | 19 of 19, with 1 error left out | 83 to 100 |

How to read the interval: with only 20 questions, "19 of 20" means the true rate could plausibly
sit anywhere from 76% to 99%.

| Other measure | Result |
|---|---|
| Unanswerable questions that got an answer anyway | 0 of 5 in every arm |
| "Does any passage answer this?" on the 20 answerable rows | 0.96 to 0.99 |
| The same on the 3 unanswerable rows that reached Jev | 0.02, 0.05, 0.07 |
| Type label right | 21 of 23 with option text, 22 of 23 in the state |
| Jev replies that passed the validator | 46 of 46 |
| Median time per call | Jev 116 ms and 113 ms; Claude over the whole corpus 900 ms (608 to 1,339) |

The printed summary is in
[`docs/results/first-signal-2026-10-08.txt`](docs/results/first-signal-2026-10-08.txt) and every
row's answers are in
[`docs/results/first-signal-2026-10-08.json`](docs/results/first-signal-2026-10-08.json). You can
rebuild the summary from the rows for free, with no keys:

```bash
.venv/bin/python -c "import json; from evals import first_signal as f; print(f.report(f.summarise(json.load(open('docs/results/first-signal-2026-10-08.json')))))"
```

### What it means

- **The plumbing works.** Ingest, search, the Jev request and its validator ran end to end, and
  the two request shapes scored the same.
- **Every arm is near the top, so this set cannot tell them apart.** The intervals overlap
  almost completely. The honest reading is "nothing is broken", not "Jev is 95% accurate".
- **At this size the pipeline has no accuracy case.** One Claude call over all 41 passages did
  as well as search plus Jev. The baseline was added to expose exactly this. The pipeline's case
  rests on a bigger corpus and on the verifier, and neither has been tested.
- **The Claude number is flattered.** Its one error was the row Jev also missed, "walk me
  through changing the rear pads". The answer hit the 1,024-token cap and was thrown away, so the
  row left Claude's rate instead of counting against it. The cut-off text was not saved; most
  likely Claude tried to write out the whole job.
- **That row is the one real finding.** A whole-job question cannot be answered from one
  passage. Jev picked step 1 where the question set expected the overview, and neither is a good
  answer. A question typed `task` should return the job's steps.
- **Keyword search alone is not safe.** For "what is the lug nut torque" it ranked the battery
  terminal nut passage first. Jev picked a lug nut passage.
- **Type labels were mostly right.** The misses: a tools question labelled `step` where the set
  expected `task` (both shapes), and "can i blow brake dust off with compressed air" labelled
  `step` instead of `hazard` (option-text shape only). The second kind matters, because the plan
  quotes hazard passages word for word.

### What the numbers cannot tell you

- **One person wrote the documents and the questions.** Questions written by the corpus author
  tend to reuse its words, which makes search look better than it is.
- **25 rows is small.** A set this size can tell 95% from 50%. It cannot tell 95% from 85%.
- **The corpus is synthetic and short.** Nothing here says how this behaves on a real service
  manual.
- **Nothing was checked against an outside fact.** Every "right" answer is right according to
  the same person who wrote the passage. Milestone 2 adds a real public document for that.
- **Timings are one afternoon, one laptop, one network.**

## Next: milestone 2

The plan paused after milestone 1 for a go or no-go decision by Travis, the repo's author. On
2026-10-09 he chose to continue. Milestone 2 now has a task breakdown,
[`docs/superpowers/plans/2026-10-09-milestone-2-corpus-and-question-sets.md`](docs/superpowers/plans/2026-10-09-milestone-2-corpus-and-question-sets.md).
**The build started on 2026-10-11 on the `milestone-2` branch and is not finished;
[`docs/HANDOFF.md`](docs/HANDOFF.md) says how far it has got.** The numbers in this section are
what the plan sets out to build, not results.

| # | Milestone | Status |
|---|---|---|
| 0 | Scaffold | Done |
| 1 | First signal: continue or stop | Done 2026-10-08 |
| 2 | Full corpus and question sets | In progress on the `milestone-2` branch |
| 3 | Settle the pick on the dev set; measure type filtering offline; baselines | Not started |
| 4 | Answer step, code checks and verifier, tested against planted bad answers | Not started |
| 5 | Freeze the settings, then one scoring session on the test set | Not started |
| 6 | Server, audio, test page. Dropped if the idea loses | Not started |
| 7 | Write-up | Not started |

Milestone 2 builds no feature. It builds the thing every later milestone is measured with: more
documents, a much larger question set, and guards that keep the people tuning the pipeline from
tuning it to the answers. It makes no paid call, and nothing leaves the laptop.

### What milestone 2 builds

- **A bigger corpus: from 41 passages to 131, in 16 documents.** Ten more invented documents:
  a brake fluid flush, a coolant refill, an alternator, a transmission service, an air filter,
  drum brakes, shop waste and lift operation, plus a second copy of the brake pad job and the
  oil change for a second fictional vehicle, the *Larch pickup*. The second vehicle is the
  point: the same job title now has two different right answers.
- **One real document.** OSHA's five-page bulletin
  [*Asbestos-Automotive Brake and Clutch Repair Work*](https://www.osha.gov/sites/default/files/publications/SHIB072606.pdf)
  (SHIB 07-26-06), a US government work. A test will hold the copy in the corpus equal to the
  source, word for word and in order, so nothing can be dropped or reworded.
- **8 anchor questions** on that bulletin, each with a quote and a page number. A person checks
  every one against the PDF. This is the only fact in the whole measurement that comes from
  outside the pipeline.
- **175 questions:** 150 new ones and the 25 from milestone 1. 100 are held back as the test set
  (40 paraphrases, 20 direct, 20 confusers, 20 unanswerable) and 75 are for tuning, 50 of them
  new.
- **Most new questions written blind.** A local Gemma 4 model sees only document titles and
  section headings, then writes what a mechanic would ask. It cannot copy wording it never saw,
  and it is a different model family from Jev and from Claude, so it does not favour either arm.
  The plan requires at least 36 of the 60 new paraphrases, 15 of the 30 direct questions and 12
  of the 30 unanswerable ones to come from it. The 30 confusers are written by hand, because a
  confuser has to be aimed at a twin passage.
- **A rule that keeps paraphrases honest.** A paraphrase may share with its answer passage only
  words on an exempt list of part, tool, fluid and vehicle names. The rule decides whether a
  blind question counts as a paraphrase or a direct question, so the author does not.
- **10 spoken questions,** recorded by Travis from the list of document titles only, to count
  later how many part names and numbers survive transcription. The audio stays on his laptop.

One finding already came out of writing the plan. Run in a scratch copy against the milestone 1
rows, the paraphrase rule reclassified 7 of the 10 questions that milestone 1 called
paraphrases: they reuse plain words from their answer passage, such as *hang*, *take* and
*first*. That is the weakness named under
[What the numbers cannot tell you](#what-the-numbers-cannot-tell-you), now counted.

### What could flatter the numbers, and what the plan does about it

| Risk | Guard |
|---|---|
| The author knows which questions will be held back, and writes them to suit | The split is by a hash salted with a word Travis gives only after every question is final |
| The corpus, the exempt list or a held-back question is edited after results are seen | A lock file holds a hash of each. Every run checks it and refuses to start if one changed |
| Someone runs the pipeline on the held-back questions early | The loader refuses the test set until a freeze file, written at milestone 5, names the lock |
| Questions copy the documents' wording, so keyword search looks better than it is | Blind writing, plus the paraphrase rule |
| The answer labels are wrong | Travis checks 20 labels picked by a second word, before the split. Twenty rows give a wide interval: 19 of 20 right means anywhere from 76% to 99% |
| Only answerable questions name a vehicle, so the word gives the answer away | Unanswerable questions name a vehicle as often, and the lock refuses a set where the two rates differ by more than 15 points |
| The new set is no harder than milestone 1, and every arm sits at the top again | A free keyword-only check before the split, compared with milestone 1's 17 of 20. If the set is no harder, Travis decides whether to add questions |

These guards catch mistakes. They do not stop a determined author: the lock file can be
rewritten, and the author has read every question it protects. What makes a change visible is
git history, which is why the lock's hash goes in its commit message.

### Decisions, and what the plan recommended

These were Travis's to make. The build went ahead on 2026-10-11 with the plan's recommendation
for each, and any of them can still be reopened before the split is locked.

| Decision | The plan's recommendation | The alternative |
|---|---|---|
| The real document | The OSHA brake and clutch bulletin above | The regulation text itself (29 CFR 1910.1001 Appendix F), or OSHA's guidance on jacks |
| Who writes the new questions | A local Gemma 4, blind | The author writes all of them, as at milestone 1 |
| Set size | 175. With the 25 milestone 1 questions counted inside 150, only 25 new ones would be left to tune on | Keep 150 |
| Planted bad answers | Write them at the start of milestone 4, before the verifier, because their shape depends on the answer step | Write them now against a guessed shape |

Four jobs are his alone, about 40 minutes in all: give the two words, check the 20 labels, check
the 8 anchor answers against the PDF, and record the 10 spoken questions.

### Where it departs from the design

`docs/design.md` is the plan as approved. The milestone 2 breakdown differs from it in these
places, each still under review:

- **175 questions,** where the design says about 150.
- **Planted bad answers move to milestone 4,** where the design lists them with the other sets.
- **The exempt list is kept by hand,** where the design builds it from headings. Most part
  names appear only in passage text.
- **Every question about one vehicle's document names that vehicle.** The design has one
  vehicle and is silent on this. Nothing in the pipeline knows which car is in the bay, so the
  question stands in for a work order.

### Where the changes proposed after milestone 1 landed

1. **Harder rows before more rows.** This milestone: the second vehicle, blind questions, the
   paraphrase rule and 30 hand-aimed confusers.
2. **Treat the one-prompt Claude arm as a contender.** Opens milestone 3, measured on all 131
   passages.
3. **Return a job's steps for a whole-job question.** Those questions will be marked with the
   document whose steps are the answer. Scoring them that way is milestone 3.
4. **Fix the two measurement gaps.** Opens milestone 3: count a cut-off baseline answer as a
   miss and save its text, and record Claude's token usage.

Milestone 3 also starts with a gap this plan found and left open on purpose. The search index
and the text Jev reads hold a passage's title, heading and body, but not its vehicle, so two
vehicles with the same job title look alike to both. The new questions will measure how much
that costs before anything is changed.

### How the plan was checked

One independent reviewer read it and its findings are built in, including the salted split, the
larger tuning set and the vehicle-word guard. The reviewer was the same model family as the
plan's author, so it is a second read and not an independent one. The plan's module and test
code was extracted into a scratch copy of this repo and run: the 59 new tests that can run
without the corpus and question files pass. The call to the local Gemma model was not tried at
review time. It has run since: three batches on 2026-10-11, 576 lines in `evals/blind_raw.jsonl`,
and no more are to be run.

### Where teammates could help most

Suggestions, not assignments.

- **Write questions blind.** Read only the document titles, then write what a worker would ask.
  A person's questions are better than a model's. Tell Travis before the split is locked, since
  the plan would need one more writer label to count them apart.
- **Be the second person on a check.** The 20 labels and the 8 anchor answers are each read by
  one person. A second reader turns one opinion into a measured agreement.
- **Bring real questions.** Questions heard in interviews and on-site observation make better
  test rows than invented ones.
- **Record spoken questions** in different voices and with background noise.
- **Be a second grader** at milestone 5. One grader's opinion is a weak reference.

## Technology stack and why

| Layer | Choice | Why |
|---|---|---|
| Language | Python 3.12 or newer, standard library only | Nothing to install: make a venv and all 79 tests run. Flask is listed in `requirements.txt` for the milestone 6 server and nothing imports it yet |
| Document store and search | SQLite with an FTS5 keyword index and porter stemming | The corpus is small and part names are exact words, which keyword search finds. Rather than embeddings and a vector database, which add a model download or another paid API with no evidence yet that they are needed |
| Classify and pick | Jev 1.13.0 from TypeSafe | It returns choices and probabilities, never text, so the step that picks the source cannot invent a value. About 115 ms a call. The version is pinned because `jev-latest` is an alias that moves |
| Answer | Claude Haiku 5.5 with Citations on and thinking off | Citations tie each sentence to the passage it came from, which the planned verifier checks. Haiku rather than a larger model because the job is two sentences from one passage |
| HTTP | `urllib` rather than the vendors' SDKs | Keeps the install at zero. The cost is hand-written error handling, which the tests cover |
| Tests | `unittest` with fake local HTTP servers | Standard library, offline, no keys |
| Speech to text (planned) | whisper.cpp running locally | Audio never leaves the machine. Not built |

## Architecture

The vertical line is the trust boundary. Everything left of it runs on your machine. Only text
crosses it. Steps marked `[planned]` are in the plan and not in the code.

```
            ON YOUR MACHINE                                |   SENT OUT (text only)
                                                           |
  corpus/*.md --ingest--> SQLite: chunks + FTS5 index      |
                                |                          |
  spoken question               |                          |
     | [planned] whisper;       |                          |
     v audio stays local        v                          |
  question text ---------> keyword shortlist, top 12       |
                                |                          |
                                +--- question + passages --|--> Jev (TypeSafe)
                                |<-- type, pick, answerable|--- choices and
                                |                          |    probabilities only
                           validate the reply              |
                           (a bad reply is an ERROR)       |
                                |                          |
                      [planned] check the pick             |
                                |                          |
                                +--- question + passage ---|--> Claude Haiku 5.5
                                |<-- answer with citations-|--- [planned]
                                |                          |
                      [planned] verify: code, then Jev     |
                                |                          |
                      [planned] verdict, answer, sources   |

  Baseline arm (built): question + all 41 passages --------|--> Claude Haiku 5.5
```

The two API keys live in `.env` on your machine. There is no client or browser code, so no key
is ever shipped anywhere.

### The design decision worth explaining

**The model that chooses the source cannot write, and the model that writes does not choose the
source.** Jev only returns a choice among the options it was given, with a probability for each.
It can pick the wrong passage, and the validator rejects any reply that names something outside
the options, but it has no way to produce a torque value that is in no document. In the plan,
Claude then writes from the one passage Jev picked; that step is not built.

Building this exposed a constraint that changed the request. **Jev answers each question against
the state alone.** A yes/no question cannot see the text of another question's options. So the
planned "does any passage answer this?" question only works when the passages sit in the state.
The code builds two request shapes, and milestone 1 ran both:

| Shape | State | Passage options | "Does any passage answer this?" |
|---|---|---|---|
| `options` | The question | Each option's text is a passage | Left out, because it could not see the passages |
| `state` | The question and all shortlisted passages | Bare tags such as `p_ak` | Included |

In both shapes the option tags are dealt in a hashed order, so a tag says nothing about where
the keyword search ranked its passage, and the option order is shuffled per question.

What the design does not claim:

- **It does not claim retrieval is needed.** At 41 passages one Claude call did as well. That
  question is open until the corpus is bigger.
- **It does not claim the answers are safe.** No answer step or verifier exists yet.
- **It does not defend against text in a document that tries to steer the model.** The plan
  measures that at milestone 4 and does nothing to stop it.
- **It does not claim anything about real manuals, real voices or a noisy shop.**

### Where the code differs from the plan

`docs/design.md` is the plan as approved, kept unedited. The code differs in these places:

- **Tests use `unittest`,** where the plan says `pytest`.
- **The eval is `python -m evals.first_signal`,** where the plan says
  `python -m evals.run --first-signal`.
- **Two Jev request shapes exist,** where the plan has one request with all three questions. The
  reason is the constraint described above.
- **Most of the planned layout does not exist yet:** `app/pipeline.py`, `answer.py`,
  `checks.py`, `server.py`, `transcribe.py`, `config.json`, `static/` and the other eval sets.

Not in this project: a live URL, screenshots, authentication, and deployment.

## Data formats

### A corpus file

One markdown file is one document. Front matter names the title and the vehicle. Each
`## [type] Heading` starts one passage, called a *chunk* in the code. Text before the first
heading belongs to no chunk.

```markdown
---
title: Rear brake pad replacement
vehicle: Tarn sedan
---

SYNTHETIC TEST DOCUMENT. The vehicle is fictional and every value here is invented. Do not use for real work.

## [task] Overview

Replacing the rear brake pads on the Tarn sedan takes about an hour and a quarter for both sides. ...

## [step] 1. Lift and wheel removal

Chock the front wheels and release the parking brake. ...
```

| Type | Meaning | In the corpus |
|---|---|---|
| `train` | Background: how or why something works | 5 |
| `task` | A whole job, or what a job needs | 5 |
| `step` | One detail inside a job: a value, a part, a tool | 20 |
| `hazard` | Safety, protective gear, disposal, risk to a person | 11 |

A chunk's id is `<file name without .md>#<n>`, counted from 1 in file order, for example
`rear-brake-pads#5`. **The ids are positional:** adding or moving a section renumbers the ones
after it, and the question set names its answers by id.

### The `chunks` table

Defined in `app/db.py`. There is no migration file: `ingest` drops and rebuilds both tables on
every run. The database file is written under `data/`, which git ignores.

| Column | Type | Constraint | Purpose |
|---|---|---|---|
| `id` | text | primary key | `<file stem>#<n>` |
| `doc` | text | not null | The file stem, such as `rear-brake-pads` |
| `title` | text | not null | From the front matter |
| `vehicle` | text | not null | From the front matter; empty when the file names none |
| `section` | text | not null | The heading text after the type tag |
| `type` | text | not null | `train`, `task`, `step` or `hazard`. Checked by the parser, not by a SQL constraint |
| `body` | text | not null | The section's text |

`chunks_fts` is an FTS5 virtual table with two columns: `id` (stored, not indexed) and `text`
(title, heading and body joined), tokenized with `porter unicode61` so that *bolts* matches
*bolt*.

### A question row

`evals/first_signal.jsonl`, one JSON object per line:

```json
{"id": "c01", "kind": "confuser", "type": "step", "text": "what's the torque on the rear caliper bracket bolts", "gold": ["rear-brake-pads#6"]}
```

| Field | Meaning |
|---|---|
| `id` | Row name. The letter is the kind: `p`, `d`, `c`, `u` |
| `kind` | `paraphrase`, `direct`, `confuser` or `unanswerable` |
| `type` | The label the author expects from Jev, or `other` for an off-topic question |
| `text` | The question as a worker might say it, lower case, no punctuation rules |
| `gold` | The chunk ids that count as right. Empty for an unanswerable row |

### A result row

`docs/results/first-signal-2026-10-08.json` holds one object per question: the question row plus
what each arm did.

| Field | Meaning |
|---|---|
| `shortlist` | Chunk ids from the keyword search, best first |
| `jev.options`, `jev.state` | One entry per request shape: `pick` (chunk id or null), `type`, `p_none` and `p_top` (probability of `none` and of the top option), `ms`, `input_tokens`, and `answerable` in the `state` shape only. `{"skipped": true}` when the shortlist was empty, or `error` when the reply failed |
| `claude` | `pick` (the first chunk cited, or null for `NONE`), `text`, `ms`; or `error` |

## Secrets, and what leaves your machine

- **Two keys, both local.** `TYPESAFE_API_KEY` and `ANTHROPIC_API_KEY` sit in `.env`, which git
  ignores. Keep the file at mode 0600. There is no publishable key, because there is no client.
- **Keys are kept out of error text.** Both clients strip the key from any error before it is
  shown or saved. A test proves this for the Claude client. The Jev client uses the same
  approach and has no test for it yet.
- **What is sent to TypeSafe:** the question and up to 12 shortlisted passages.
- **What is sent to Anthropic:** the question and, in the baseline arm, all 41 passages.
- **What is never sent:** audio. Speech to text is planned to run on the machine.
- **Only invented documents and our own typed questions have been sent so far.** Sending a real
  shop's documents or a worker's voice to either company is a separate decision for the team.

## Local setup

Needs Python 3.12 or newer and git. Tested on macOS with Python 3.12 and 3.14. Python 3.9 fails.
Versions 3.10 and 3.11 and Windows are untested; on Windows the interpreter is
`.venv\Scripts\python`.

```bash
git clone git@github.com:travisstephenfraser/cs160-delightfully-ai.git
cd cs160-delightfully-ai
python3 --version                 # 3.12 or newer
python3 -m venv .venv

# free, offline, no keys: 79 tests in about 4 seconds
.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -t .

# paid (under 2 cents, see Cost): the milestone 1 measurement
cp .env.example .env && chmod 600 .env    # then put the two keys in .env
.venv/bin/python -m evals.first_signal
```

The repo is private, so cloning needs an invitation to it. `gh repo clone
travisstephenfraser/cs160-delightfully-ai` works too.

Steps that are easy to miss:

- **The keys are read from the `.env` file, not from your shell.** `export ANTHROPIC_API_KEY=...`
  has no effect. Without `.env` the run stops before any call is made.
- **Your Python needs SQLite with FTS5.** Most builds have it. If the tests fail with "no such
  module: fts5", yours does not.
- **No `pip install` is needed yet.** `requirements.txt` lists Flask for milestone 6.
- **The paid run writes to `data/` and `evals/out/`,** which git ignores. The committed copy of
  the 2026-10-08 run is in `docs/results/`.

## Environment variables

Names only. The template is [`.env.example`](.env.example).

| Name | Where | Purpose |
|---|---|---|
| `TYPESAFE_API_KEY` | `.env` on your machine, read by `evals/first_signal.py` | Calls to Jev at `api.typesafe.ai` |
| `ANTHROPIC_API_KEY` | `.env` on your machine, read by `evals/first_signal.py` | Calls to Claude at `api.anthropic.com` |

## Tests

```bash
.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -t .
```

79 tests pass and 0 are skipped. All of them are hermetic: they use fake HTTP servers on the
local machine and need no keys or network. The only thing that needs keys is the paid eval,
which is a measurement and not a test.

| File | Tests | What it proves |
|---|---|---|
| `tests/test_db.py` | 9 | Typed headings become numbered chunks; a heading with no type or a file with no title raises; ingesting twice leaves one copy; every answer id named in the question set exists in the real corpus |
| `tests/test_retrieve.py` | 13 | Filler words are dropped; punctuation that would break a search never reaches it; misheard words bring the word that was meant; the shortlist is capped, ordered, and empty when nothing matches |
| `tests/test_jev.py` | 21 | Both request shapes are built as described; tags do not give away search rank; the validator rejects seven kinds of bad reply; a temporary failure is retried once and a rejected key is not retried |
| `tests/test_claude.py` | 7 | Each chunk is sent as its own citable document; an HTTP error never contains the key; a refusal or a cut-off answer is a failure, not an answer |
| `tests/test_score.py` | 12 | The interval matches known values (16 of 20 is 58 to 92); zero rows is an error, not a rate; a citation pointing past the documents names no chunk |
| `tests/test_first_signal.py` | 17 | Errors leave the rates and are counted apart; a row with an empty shortlist counts as a miss; a run where an arm gave one answer for every row is refused |

Output from a fresh clone on 2026-10-08:

```console
$ .venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -t .
...............................................................................
----------------------------------------------------------------------
Ran 79 tests in 4.070s

OK
```

### Falsification

A test that cannot fail proves nothing, so two guards were switched off on a scratch copy of the
repo, never in the working tree, and the suite was run again. Output trimmed to the result lines.

With `jev.validate` made to return at once:

```console
FAIL: test_a_choice_that_is_not_one_of_the_options_is_invalid
FAIL: test_a_missing_question_is_invalid
FAIL: test_a_noul_outside_zero_to_one_or_missing_is_invalid
FAIL: test_a_probability_outside_zero_to_one_or_not_a_number_is_invalid
FAIL: test_a_reply_from_another_model_version_is_invalid
FAIL: test_a_reply_with_no_answers_is_invalid
FAIL: test_probabilities_must_cover_exactly_the_options
Ran 79 tests in 4.074s
FAILED (failures=7)
```

With `check_degenerate` made to return at once:

```console
FAIL: test_none_for_every_row_is_refused
FAIL: test_one_pick_for_every_row_is_refused
FAIL: test_one_type_label_for_every_row_is_refused
Ran 79 tests in 4.074s
FAILED (failures=3)
```

## Cost

The 2026-10-08 run, 25 questions. Prices are as read on 2026-10-08.

| Call | Calls | Tokens | Price | Cost |
|---|---|---|---|---|
| Jev, both shapes | 46 | 61,133 input, measured | $0.042 per million input; output is free | $0.003 |
| Claude Haiku 5.5, whole corpus | 25 | Not recorded. Roughly 3,000 to 4,000 input per call, estimated from the 9 KB corpus | $0.10 per million input, $0.50 per million output | About $0.01, estimated |

Total: under 2 cents, and the Claude part of that is an estimate. Two of the 25 questions made
no Jev call because the keyword search matched nothing.

## Known limitations and what I would do next

- **One author wrote the corpus and the questions.** Fix, planned for milestone 2: most new
  questions written blind by a local model of a different family, a person checking 20 answer
  labels, and one real public document. Questions written blind by teammates would be better
  still. What stays true after milestone 2: one model family wrote the corpus and the confusers
  and labelled every question.
- **Every arm scored near the top on 25 easy rows.** Fix: harder rows before more rows, then the
  175-row set with a dev and test split, and a free check that the new set is harder before it
  is locked.
- **No fact from outside the pipeline anchors any result.** Fix: the 8 anchor questions on the
  real document, each checkable by a person.
- **The Claude baseline's rate leaves out its one failure,** and the cut-off answer's text was
  not saved. Fix: count a cut-off answer as a miss for that arm and save what came back.
- **Claude's token usage is not recorded,** so its cost is an estimate. Fix: save the `usage`
  block from each reply.
- **A whole-job question cannot be answered from one passage.** Fix: return the job's steps
  when the type is `task`, and score that.
- **Type labels confuse `task` with `step`, and once `hazard` with `step`.** Fix: the plan's
  hazard rule also fires when the picked passage is itself tagged `hazard`; the full set gets a
  confusion table.
- **Search matches words, not meaning.** A question that shares no content word with any
  document gets no answer and no model is asked. That was right for the two rows it happened to
  here, and it would be wrong for a synonym. Fix: the paraphrase rule at milestone 2 measures how
  often; the alias list in `app/retrieve.py` is the first lever. Embeddings stay out of scope.
- **Chunk ids are positional.** Editing a document renumbers its chunks and breaks the question
  set's answer ids. A test fails when an id goes missing. Fix: stable ids, if the corpus starts
  to change often.
- **The Jev client's key scrubbing has no test.** Fix: the same test the Claude client has.
- **Nothing defends against a document that carries instructions for the model.** Fix: none
  planned; milestone 4 measures it with planted rows.
- **There is no answer step, verifier, server or audio.** Fix: milestones 4 and 6.
- **Only macOS with Python 3.12 and 3.14 has been tried.** Fix: run the suite on a teammate's
  machine and record the result here.

## Terms

| Term | Meaning here |
|---|---|
| Chunk, passage | One section of a document, the unit that gets searched, picked and cited |
| Shortlist | The 12 best keyword matches for a question |
| Jev | A classifier model from TypeSafe. It answers questions with a choice or a yes/no number, never with text |
| State | The text Jev reads before answering. Each question is answered against the state alone |
| Gold | The chunk ids the question's author marked as right |
| Confuser | A question with a near-identical passage for a different job, such as front and rear brakes |
| Baseline | A simpler method run on the same rows, to show whether the pipeline earns its complexity |
| Arm | One method being compared |
| 95% interval | The range the true rate plausibly sits in, given how few questions were asked. Computed with the Wilson method |
| Dev and test | Questions used for tuning, and questions held back for one final score |
| Blind question | A question written by someone, or a model, that saw only document titles and headings, never a passage |
| Lock | A file of hashes written when the dev and test split is made. A run refuses to start if the corpus or a held-back question no longer matches it |
| Anchor | A question whose right answer a person has checked against a document from outside the project |

## License

MIT. The full text is in [`LICENSE`](LICENSE).

## Contributing

Team 20 members: make a branch, write the test before the code, run the suite with warnings as
errors, and open a pull request. If you change anything in `corpus/`, expect answer ids in
`evals/first_signal.jsonl` to move. Not accepting contributions from outside the team.
