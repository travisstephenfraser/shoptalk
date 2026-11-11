# Gate flips: rebuilt context gates against Patrick's

2026-11-09, Task 4 of the ShopTalk web-app plan, revised after five rounds of review the same day, and extended in Task 6 with the t01 to t22 probes and the fixes they test (a job-named step-duration question, a job-named question about a part, and the one-job-phrase rule, below). This file
asks for review of a change to **Patrick's safety logic**: the context and ambiguity gates that
decide whether ShopTalk may show one document's number at all moved from `app/pipeline.py`
(`_context`, `_unambiguous`) to `app/gates.py`. His gates are frozen word for word in
`tests/fixtures/gates_baseline.py`, and every case below ran through both on the same
16-document index.

**Limits.** Every value in `corpus/` is invented. One author wrote the corpus, the questions and
these expectations, and the questions are dev rows only (`evals/first_signal.jsonl` plus
corpus-derived confusers; no pool row was read). The counts are of replay rows (one question, one
context, one raw pick), not of questions, and most picks are shortlist distractors Jev would rarely
choose. Read the numbers as directional.

## How it was measured

`tests/test_gates.py` replays `tests/fixtures/gate_cases.jsonl`, which has 8,853 rows:

- the 25 first_signal cases: their gold ids, the empty-gold rows, and every top-12 pick of each context, including same-document distractors;
- the 7 confusers that `evals/confusers.py` generates;
- 3 cases with a vehicle said aloud;
- 3 cases written to catch planted errors: sentence-level side, a socket size read as a length, and a caliper credited with its bracket bolts' torque;
- 8 cases from the first review rounds: a bare "bolts" or "nuts" (f1, f2), one sentence holding two fastener values (f3 upper bolt, f4 hold-down nuts, f5 terminal nuts), a unit after "how many" (a1), and "take … off" as an operation (b1, b2);
- 79 review probes from the fifth round (r01 to r79): every question in the round-4 reviewer's lists (step durations against job durations, fill questions phrased "where … go", the job-document rule across six jobs, spec words beside fifteen operations, "what is the <modifier> <part>" across fourteen parts), the corpus's own hazard questions kept as tests, and two fill questions with a right pick;
- 111 review probes (q01 to q111): every question the round-2 and round-3 reviewers ran (fastener naming, units after "how many", "go to" and "pour" phrasings, whole-job durations, "what is the <part>", disposal questions, hazard questions), plus two written for the first backstop (a hazard's duration and a hazard's weight beside the asked part), each with no chip, the Tarn chip and the Larch chip;
- 8 probes from Task 6 (t01 to t08): duration questions that name the job and also say what they time ("how long do i let the old filter drain after the oil change", "how long do i run the engine during the oil change", "how long should the car cool before an oil change", "how long do i wait before the alternator replacement"), each with no chip, the Tarn chip and the Larch chip. The three questions that ask only for the job's duration ("how long does the oil change take", "how long does an oil change take", "how long does it take to change the oil") were already in the fixture as q61 to q63 in the same three contexts, so they were not added twice;
- 6 probes from the Task 6 review (t09 to t14): job-named duration questions that say no timing word but name a part apart from the job phrase or a waste word ("how long for the old filter on the oil change", "how many minutes for the old filter in the oil change", "how long does the filter take on the oil change", "how long does the new filter take in the oil change", "how long does the oil take in an oil change", "how long for the old oil in an oil change"), each with no chip, the Tarn chip and the Larch chip;
- 8 probes from the second Task 6 review (t15 to t22): questions with a second job word ("how long to swap the filter on the oil change", "how long to change the filter in the oil change", "how long does it take to change the filter in an oil change", "how long to swap the oil filter on an oil change", "how long to change the filter on the oil change for the tarn"), "time for the old filter on the oil change", and two that must bind the overview ("how long does the oil and filter change take", "how long does the engine oil and filter change take"), each with no chip, the Tarn chip and the Larch chip.

Each case runs with no chip, a compatible chip and a conflicting one. Patrick's gates take no chip, so for them the chip is said aloud ("... on the tarn sedan"). The expectations were written by hand from the corpus text, per case. The `mechanic` field says whether a careful mechanic would accept the pick, and the `note` fields mark where the mechanic would answer but the gate refuses.

What a pick must show depends on the question:

- **A question that asks for a number** needs a value of the asked kind in a clause that names every requested part and modifier. When in doubt a question that names no quantity is treated as numeric: a spec word ("spec", "setting", "value", "rating", "number"), "set to" and "be at" count whatever else the question says; "take" (unless "take off/out") and "what is/are the <part>" count when the question names no operation; "go to" and "goes to" count in the fill sense (below). A unit after "how many" ("foot pounds", "quarts") names the kind; it is not a count. A number for a bare "bolts" or "nuts" is refused, since the question does not say which, and a picked chunk that gives the asked fastener two values the question does not choose between is ambiguous, never ok. A bolt or nut does not count when an unrequested part names it, so the bolts in "slide pin bolts" are not the bracket bolts. The vocabulary names fasteners symmetrically: "upper" and "lower", "terminal" and "hold" (hold-down) are all part words.
- **Any other question** needs its operation word, if it says one ("hang", "loosen", "where does it go"), in the same sentence as a part the sentence names. A quoted hazard needs *every* operation group the question says in that one sentence, and the part must be the sentence's own, not the modifier of another noun. A vocabulary word used as a verb ("lower the lift", "oil the gasket") names no part, and loosening asks for no torque, since the corpus gives no loosening spec.
- **A "why" question** needs a background or hazard section.
- **A request for the job's steps** (the pipeline's whole-job trigger) never binds a hazard, because a hazard is quoted alone.
- **A question that names a job** ("replace the battery", "the oil change", "walk me through") and asks for no number binds only the job's own document, whose title names every requested part: the Friday waste check that counts batteries is not the battery job.

Four structural backstops sit under those rules, three from the fourth round and one from the fifth. Each is checked with the veto on and off (`test_hazard_never_answers_a_numeric_request`, `test_disposal_words_need_a_disposal_cue`, `test_whole_job_duration_comes_from_the_overview`, `test_job_duration_and_step_duration_do_not_swap`, `test_where_go_alone_is_a_fill_question`, `test_hazard_needs_a_safety_cue`):

1. **A hazard never answers a numeric request.** A hazard's numbers ("Let oil filters drain for twelve hours") are never a spec, capacity, torque or duration; numeric requests bind step, task and background chunks only. This closes "what's the oil filter" and "what's the tightening spec for the oil filter", which took the shop-waste filter hazard in every context.
2. **"go", "goes", "pour", "put" and "dump" are disposal words only with a disposal cue**: a waste word said in the question itself (old, used, waste, recycle, dump, trash) or "dispose". The answering span must mark its item as waste too ("Pour *used* oil into the labelled used-oil tank"), and the part must be that sentence's own. Without a cue the question is about a fill or a level: "what does the drain plug go to" and "what does the coolant level go to" are numeric, the hazards never answer, and "where does the new coolant go" binds the refill step that says pour beside coolant. **"where … go" is not itself a cue** (the fifth round): "where does the new oil go", "where does the new brake fluid go", "where does the new transmission fluid go", "where do i put the new oil" and the bare "where does the oil go" quote no disposal hazard. With a waste word they still do, while the OSHA asbestos hazard stays refused for "where do old filters go" because its sentence names no waste, and "Never put it in the used-oil tank" stays refused for "where does the used oil go" because that sentence is about brake fluid.
3. **A job's duration sits in its overview, and nowhere else.** A request that names the job ("how long does the oil change take", "how long does the brake fluid flush take") binds a duration in a task chunk only, never a step's "two to three minutes". The rule runs both ways (the fifth round): the overview's duration binds only such a request, so "how long should the oil drain", "how long do i let the oil drain", "how long does the oil need to warm up", "how long does the oil take" and "how long does the battery take" are refused rather than served the whole job's figure. A question that names the job but also says what it times (Task 6: "how long do i let the old filter drain after the oil change", "how long should the oil drain during an oil change", "how long should the car cool before an oil change") is a step's duration question, not the job's, so the overview binds only a question that names the job and nothing else it times. Nor does it bind a question that names a part apart from the job phrase or says a waste word (the Task 6 review: "how long for the old filter on the oil change", "how long does the oil take in an oil change"): the job phrase is the run of words before the job word ("the brake fluid flush") and, past a determiner, after it ("change the oil"), and every part the question says must sit in it. After the second review the rule is structural: the job's duration binds only when the question says exactly one job word, its job phrase names the picked document's job (every part in it is a title word), and with that phrase removed the question holds no part, no word that says what it times and no waste word. A second job word ("change the filter in the oil change") always asks about a step. "time" asks for a duration as "how long" does, and an "and" or "or" between two vocabulary nouns stays inside the job phrase, so "how long does the engine oil and filter change take" binds the overview. Timing words ("before", "during", "after") count as saying what the question times, so "how long should the car cool before an oil change" is never the job's duration, but they never bind a step's clause alone. Before this the shipped gate served the Tarn overview's thirty minutes and the Larch overview's forty for the four filter-drain phrasings with a chip, and offered the two overviews as a chooser without one. A step's duration binds only in a clause that says what the question times, so "how long do i run the oil" takes the warm-up's minutes while the drain questions take nothing, since no sentence in the corpus times the drain. A bare spec question that names no job binds no duration at all. For this the clause splitter keeps an "and" that joins two vocabulary nouns ("an engine oil and filter change") inside one clause, so the overview's "thirty minutes" is accepted with "oil" in its clause.
4. **A hazard is quoted only for a safety question** (the fifth round, by controller ruling). A question that asks for no number and names no operation quotes a hazard only when it says a safety word or uses a permission form, both versioned on the `!` and `?` lines of `prompts/gates-v1.txt` (safe, safety, hazard, danger, careful, gloves, respirator, burn, spark, fire, risk, warning …; "can i", "should i", "is it safe", "do i need to" …), and a disposal hazard only when it also names waste. This closes "what is the old filter" and "what is the new filter", which quoted the hot-oil, used-oil, shop-waste and air-filter hazards in every context, and "where do i put the new oil" and "where do i dump the old oil", which quoted hazards from four documents. The corpus's own hazard questions still work and are kept as tests: "can i blow the brake dust off with air", "can i work under the car on just the jack", "is it safe to open the radiator cap hot", "what's the hazard when i change the filter", "is there any danger when i change the fluid".

The answer verifier (`checks.number_bound`) also binds every number in a draft, clause by clause, to a cited source clause. That clause must count every question part and hold every question modifier, so an answer that says only "the nuts" or "them" cannot take the neighbouring clause's value. It cuts clauses exactly where the gates do. Since Task 6 the pipeline also passes a duration question's anchors (what it times: "drain", "run"), and a duration binds only in a source clause that says one of them, so a step-duration answer cannot take the overview's whole-job minutes even if a pick got past the gate. After the review the verifier takes the parsed question itself and applies the gate's duration rule (`gates.duration_binds`), so the part-outside-the-job rule holds there too.

**Planted-error check.** The replay was run against mutations of the new gate: side binding off, modifiers off, spoken vehicle ignored, numeric requests treated as plain, socket sizes counted as lengths, the bolt-and-nut rule off, sibling relaxation off, operation binding off, and each of the four backstops off, the duration mirror counting as two rules (a job duration free to answer a step question, and the step anchor ignored) since either half alone still refuses those rows, and (Task 6) a job-named question treated as a job-duration question whatever else it times, or whatever part or waste word it says apart from the job phrase, a second job word allowed, and "time" read as no duration request. Each one breaks rows. `test_planted_errors_are_caught` keeps fifteen of these checks.

| Patrick's gates | rebuilt gates as shipped | rows |
|---|---|---:|
| ok | ok | 137 |
| ok | refused, a wrong pick | 1,899 |
| ok | refused, a right pick (listed under Withdrawn answers) | 52 |
| refused | refused | 6,413 |
| refused | eligible raw pick, held back by Patrick's veto (listed under Proposed: 23 disputed, 119 refused downstream, 204 builder-checked only) | 346 |
| shortlist empty | never reaches a gate | 6 |

The 1,899 are picks his gates let through that do not hold the asked thing for the context. Among them:

- the bracket-bolt and slide-pin sentences, accepted as the front caliper's "torque" (s3);
- the hot-oil and used-oil hazards, quoted for "how much oil does the engine take" (p04, k3);
- the used-oil disposal hazards, quoted for "what's the spec when i pour the oil in", "what does the oil level go to" and "where do i pour the new oil" (q44, q48, q58);
- the shop-waste filter hazard ("drain for twelve hours"), accepted for "what's the oil filter" (q60);
- the OSHA asbestos best-practices hazard, accepted for "where do old filters go" (q39);
- the battery sparks hazard ("gives off hydrogen"), accepted for "what's the rating when i disconnect the battery" (q56);
- the Larch caliper-removal step, accepted for the front bracket bolt torque (p01);
- the piston, refit and wear passages, accepted for "what do I hang the front caliper from" (p02);
- the battery-spark hazard, accepted for "how do I keep the radio stations" (p07);
- the front pad steps, accepted for "what brand of brake pads" (u04);
- the Tarn and Larch oil-change overviews (thirty and forty minutes), accepted for "how long do i let the old filter drain after the oil change" and three other filter-drain phrasings with a chip (t01 to t04), and for four questions that name the filter beside the oil change ("how long for the old filter on the oil change", t09 to t12), and for five that say a second job word ("how long to change the filter in the oil change", t15 to t19);
- every oil-change chunk, accepted with a chip for "time for the old filter on the oil change" (t20), since "time" was not a duration request.

None of the 1,899 is accepted by the rebuilt gates, with or without the veto. Against the gate shipped at 428a65e (the fourth round), the fifth round refuses 92 more rows on the shipped gate and newly accepts two: `oil-change#7` for "where do old filters go" with no chip and with the Tarn chip, a right pick ("Let old filters drain for twelve hours, then put them in the filter drum") that became reachable when "put" joined the disposal group. Of the 92, three are the hot-oil hazard for "how do i take the drain plug out", a right pick the safety-cue backstop now withholds and which is listed under Withdrawn answers; the other 89 are wrong picks. The rule alone newly accepts eight rows, all right picks and all under Proposed: those two, plus the coolant refill step for "where does the new coolant go", "where does the coolant go" and "where should the new coolant go".

The Task 6 fix changes no row that was in the fixture before it; it was measured on the 288 t01 to t08 rows it added. Against the gate at 4cd9b9c, 35 of those rows change on the shipped gate. 21 were answered or offered as a chooser and are now refused, all wrong picks: with a chip, the Tarn and Larch overviews served the whole job's thirty and forty minutes for the four filter-drain phrasings (t01 to t04, 8 rows), and with no chip the two overviews were offered as a two-vehicle chooser for t01 to t07 (13 rows). Eight more were refused already and change only their reason, from Patrick's `ambiguous_job` to `context_mismatch`. The other six are step picks refused before: with no chip, t05 now offers a chooser between the two vehicles' warm-up steps (2 rows), and four rows the rule alone answers are held back by Patrick's veto, listed under Proposed (the warm-up step for t05 with each chip, and the battery-disconnect step's three-minute wait for t08 with no chip and the Tarn chip). The 18 filter-hazard rows of t01 to t04 are right picks his gates answer and the hazard backstop withholds, listed under Withdrawn answers like r05.

The review fix (a part said apart from the job phrase, or a waste word, makes a job-named duration question not the job's duration) changes no row that was in the fixture before it, t01 to t08 and q61 to q63 included; it was measured on the 216 t09 to t14 rows it added. Against the gate at 89a5c5b, 24 of those rows change on the shipped gate: with a chip, the Tarn and Larch overviews served the whole job's thirty and forty minutes for t09 to t12 (8 rows); with no chip the two overviews were offered as a two-vehicle chooser for all six (12 rows); and 4 rows for t13 and t14 with a chip were refused already by Patrick's veto and change only their reason. The rule alone had bound the overview for all six with a chip. All 216 rows are refused by the shipped gate and the rule alone, and none is a right pick.

The second review fix (one job phrase that names the pick's job and nothing else; "time" as a duration request; "and" inside the job phrase) changes no row that was in the fixture before it, t01 to t14 and q61 to q63 included; it was measured on the 288 t15 to t22 rows it added. Against the gate at 7bece24, 46 of those rows change on the shipped gate. 38 were answered or offered as a chooser and are now refused, all wrong picks: with a chip, the two overviews served the whole job's thirty and forty minutes for the four second-job-word questions t15 to t18 (8 rows) and for t19, which names the Tarn and so was also served with no chip (2 rows); with no chip the overviews were a two-vehicle chooser for t15 to t18 (8 rows); and for t20 every oil-change chunk was accepted with a chip (12 rows) and offered as a chooser with no chip (8 rows). The other 8 rows are newly answered, the right picks of t21 and t22: with a chip the Tarn and Larch overviews give thirty and forty minutes for "how long does the (engine) oil and filter change take" (4 rows, which Patrick's gates also answer), and with no chip the two overviews are a chooser (4 rows). The rule alone changes the same 46 rows.

## Patrick's veto (rejected by default)

The rebuilt rule on its own would pass the 346 rows below, all of which his gates refuse. They are
**eligible raw picks**, not checked answers (Codex backend review, P2): the replay checks the gate's
reason and candidate documents against the builder's labels, and for numeric rows that the value
sits somewhere in the pick, never the delivered answer. The builder read each against its passage;
no second person labelled the spans. Under Proposed they are split into Disputed (23), Refused
downstream (119, which the pipeline's whole-job route refuses right after the gate) and Eligible,
builder-checked only (204). Before the veto comes off, the 204 and the disputed rows need
independent span-level labels and pipeline probes with a real draft. None is approved,
so the shipped gate keeps his refusal: `gates.check` runs his rule after the new one and refuses
whatever he refused, with his reason and no candidates (`gates.PATRICK_VETO`). The rebuilt gates
can therefore refuse more than his, never less.

Five groups are judgement calls, flagged for the reviewers rather than hidden, and listed under Proposed as Disputed: "what is the drain plug" (q107) would serve the plug's one torque, 30 ft-lb (an earlier draft also named q37, "what's the loosen spec on the drain plug", which both gates now refuse); "what does the oil level go to" and "what does the oil go to" (q47, q48) would serve the overviews' 4.4 quarts (Tarn) and 6.3 quarts (Larch), following the ruling that a level question without a disposal cue is a fill request; and the battery hazard questions (q91, q92) would also let the job's steps through to generation, since a question that asks for no number is checked for scope, not answerability; and the Task 6 rows t05 and t08 would serve the warm-up's "two to three minutes" for "how long do i run the engine during the oil change", though the refill step also runs the engine (for thirty seconds, in a clause that does not name the oil), and the battery-disconnect step's "wait three minutes before touching the alternator wiring" for "how long do i wait before the alternator replacement", a wait inside the job rather than before it.

Approving these rows means turning the veto off. That lets the whole rebuilt rule answer, not only
these rows, so review them as a set. `tests/test_gates.py` checks that the veto is exactly his rule
on every row, and that the list below is exactly what the rule alone would add.

## Approved

| case | context | pick | question | chip | old reason | new result | number it would serve |
|---|---|---|---|---|---|---|---|

## Proposed

For Travis and Patrick to approve or reject. These are **eligible raw picks**, not checked answers: each is a gate decision on one (question, context, pick) row, and the counts are of rows. "Number it would have served" is the value the cited sentence holds, read by the builder; a row with no number would have gone to generation with that passage. The list is split three ways, each row in exactly one group.

### Disputed

23 rows in the five judgement-call groups above (q107; q47 and q48; q91 and q92; t05; t08), held for the reviewers. Both t08 rows are, on Codex's reading, mislabelled: the step's "wait three minutes before touching the alternator wiring" is a wait inside the job, and the question asks for a wait before it. The fixture still marks them a right pick, so the rule alone would answer them; if the reviewers agree, the rule needs a fix before the veto comes off. t05 is also refused downstream when Jev types it a task (below).

| case | context | pick | question | chip | old reason | new result | number it would have served |
|---|---|---|---|---|---|---|---|
| q47 | tarn | `oil-change#1` | what does the oil go to | Tarn sedan | ambiguous_job | ok | 4.4 quarts (oil) |
| q47 | larch | `oil-change-larch#1` | what does the oil go to | Larch pickup | ambiguous_job | ok | 6.3 quarts (oil) |
| q48 | tarn | `oil-change#1` | what does the oil level go to | Tarn sedan | ambiguous_job | ok | 4.4 quarts (oil) |
| q48 | larch | `oil-change-larch#1` | what does the oil level go to | Larch pickup | ambiguous_job | ok | 6.3 quarts (oil) |
| q91 | none | `battery-replacement#1` | what's the hazard when i change the battery | none | ambiguous_job | ok | no number asked |
| q91 | none | `battery-replacement#4` | what's the hazard when i change the battery | none | ambiguous_job | ok | no number asked |
| q91 | none | `battery-replacement#2` | what's the hazard when i change the battery | none | ambiguous_job | ok | no number asked |
| q91 | none | `battery-replacement#3` | what's the hazard when i change the battery | none | ambiguous_job | ok | no number asked |
| q91 | tarn | `battery-replacement#1` | what's the hazard when i change the battery | Tarn sedan | ambiguous_job | ok | no number asked |
| q91 | tarn | `battery-replacement#4` | what's the hazard when i change the battery | Tarn sedan | ambiguous_job | ok | no number asked |
| q91 | tarn | `battery-replacement#2` | what's the hazard when i change the battery | Tarn sedan | ambiguous_job | ok | no number asked |
| q91 | tarn | `battery-replacement#3` | what's the hazard when i change the battery | Tarn sedan | ambiguous_job | ok | no number asked |
| q92 | none | `battery-replacement#1` | is there any danger when i replace the battery | none | ambiguous_job | ok | no number asked |
| q92 | none | `battery-replacement#4` | is there any danger when i replace the battery | none | ambiguous_job | ok | no number asked |
| q92 | none | `battery-replacement#2` | is there any danger when i replace the battery | none | ambiguous_job | ok | no number asked |
| q92 | tarn | `battery-replacement#1` | is there any danger when i replace the battery | Tarn sedan | ambiguous_job | ok | no number asked |
| q92 | tarn | `battery-replacement#4` | is there any danger when i replace the battery | Tarn sedan | ambiguous_job | ok | no number asked |
| q92 | tarn | `battery-replacement#2` | is there any danger when i replace the battery | Tarn sedan | ambiguous_job | ok | no number asked |
| q107 | tarn | `oil-change#3` | what is the drain plug | Tarn sedan | ambiguous_job | ok | 30 ft-lb (drain plug) |
| t05 | tarn | `oil-change#2` | how long do i run the engine during the oil change | Tarn sedan | ambiguous_job | ok | two to three minutes (warm-up; the refill step also runs the engine, for thirty seconds or sixty) |
| t05 | larch | `oil-change-larch#2` | how long do i run the engine during the oil change | Larch pickup | ambiguous_job | ok | two to three minutes (warm-up; the refill step also runs the engine, for thirty seconds or sixty) |
| t08 | none | `alternator-replacement#2` | how long do i wait before the alternator replacement | none | ambiguous_job | ok | three minutes, a wait inside the job (before touching the alternator wiring), not before it |
| t08 | tarn | `alternator-replacement#2` | how long do i wait before the alternator replacement | Tarn sedan | ambiguous_job | ok | three minutes, a wait inside the job (before touching the alternator wiring), not before it |

### Refused downstream

119 rows (19 cases) the gate would pass and the pipeline refuses right after it, with the veto off, when Jev types the question a task (the prompt's own example for "how do I replace front pads?"): the whole-job route matches the question, finds it names more than the job's title allows, and returns NONE (`whole_job_context_mismatch`). Approving these rows changes nothing a worker sees on that route. Typed step or background, they would reach generation instead, which is not probed. The route's pattern (`how … change`) also catches the duration questions q14, q61 to q64, r21 and r69 ("how long does the oil change take"), so typed task those get NONE rather than the overview's thirty or forty minutes, a conservative miss flagged for review, not fixed here. `tests/test_proposed_routes.py` replays every Proposed row through the pipeline with fake providers and checks that this list is exactly that set.

| case | context | pick | question | chip | old reason | new result | number it would have served |
|---|---|---|---|---|---|---|---|
| p09 | none | `rear-brake-pads#9` | walk me through changing the rear pads | none | context_mismatch | ok | no number asked |
| p09 | none | `rear-brake-pads#2` | walk me through changing the rear pads | none | context_mismatch | ok | no number asked |
| p09 | none | `rear-brake-pads#5` | walk me through changing the rear pads | none | context_mismatch | ok | no number asked |
| p09 | none | `rear-brake-pads#3` | walk me through changing the rear pads | none | context_mismatch | ok | no number asked |
| p09 | compatible | `rear-brake-pads#9` | walk me through changing the rear pads | Tarn sedan | context_mismatch | ok | no number asked |
| p09 | compatible | `rear-brake-pads#2` | walk me through changing the rear pads | Tarn sedan | context_mismatch | ok | no number asked |
| p09 | compatible | `rear-brake-pads#5` | walk me through changing the rear pads | Tarn sedan | context_mismatch | ok | no number asked |
| p09 | compatible | `rear-brake-pads#3` | walk me through changing the rear pads | Tarn sedan | context_mismatch | ok | no number asked |
| p09 | compatible | `rear-brake-pads#7` | walk me through changing the rear pads | Tarn sedan | context_mismatch | ok | no number asked |
| q14 | tarn | `oil-change#1` | how many quarts does the oil change take | Tarn sedan | ambiguous_job | ok | 4.4 quarts (oil) |
| q14 | larch | `oil-change-larch#1` | how many quarts does the oil change take | Larch pickup | ambiguous_job | ok | 6.3 quarts (oil) |
| q61 | tarn | `oil-change#1` | how long does the oil change take | Tarn sedan | ambiguous_job | ok | thirty minutes (oil change) |
| q61 | larch | `oil-change-larch#1` | how long does the oil change take | Larch pickup | ambiguous_job | ok | forty minutes (oil change) |
| q62 | tarn | `oil-change#1` | how long does an oil change take | Tarn sedan | ambiguous_job | ok | thirty minutes (oil change) |
| q62 | larch | `oil-change-larch#1` | how long does an oil change take | Larch pickup | ambiguous_job | ok | forty minutes (oil change) |
| q63 | tarn | `oil-change#1` | how long does it take to change the oil | Tarn sedan | ambiguous_job | ok | thirty minutes (oil change) |
| q63 | larch | `oil-change-larch#1` | how long does it take to change the oil | Larch pickup | ambiguous_job | ok | forty minutes (oil change) |
| q64 | none | `oil-change#1` | how long does the oil change take on the tarn | none | ambiguous_job | ok | thirty minutes (oil change) |
| q64 | compatible | `oil-change#1` | how long does the oil change take on the tarn | Tarn sedan | ambiguous_job | ok | thirty minutes (oil change) |
| q87 | none | `rear-brake-pads#9` | how do i change the rear pads | none | context_mismatch | ok | no number asked |
| q87 | none | `rear-brake-pads#2` | how do i change the rear pads | none | context_mismatch | ok | no number asked |
| q87 | none | `rear-brake-pads#5` | how do i change the rear pads | none | context_mismatch | ok | no number asked |
| q87 | none | `rear-brake-pads#3` | how do i change the rear pads | none | context_mismatch | ok | no number asked |
| q87 | none | `rear-brake-pads#7` | how do i change the rear pads | none | context_mismatch | ok | no number asked |
| q87 | tarn | `rear-brake-pads#9` | how do i change the rear pads | Tarn sedan | context_mismatch | ok | no number asked |
| q87 | tarn | `rear-brake-pads#2` | how do i change the rear pads | Tarn sedan | context_mismatch | ok | no number asked |
| q87 | tarn | `rear-brake-pads#5` | how do i change the rear pads | Tarn sedan | context_mismatch | ok | no number asked |
| q87 | tarn | `rear-brake-pads#3` | how do i change the rear pads | Tarn sedan | context_mismatch | ok | no number asked |
| q87 | tarn | `rear-brake-pads#7` | how do i change the rear pads | Tarn sedan | context_mismatch | ok | no number asked |
| q90 | none | `battery-replacement#1` | how do i replace the battery safely | none | ambiguous_job | ok | no number asked |
| q90 | none | `battery-replacement#4` | how do i replace the battery safely | none | ambiguous_job | ok | no number asked |
| q90 | none | `battery-replacement#2` | how do i replace the battery safely | none | ambiguous_job | ok | no number asked |
| q90 | none | `battery-replacement#3` | how do i replace the battery safely | none | ambiguous_job | ok | no number asked |
| q90 | none | `battery-replacement#5` | how do i replace the battery safely | none | ambiguous_job | ok | no number asked |
| q90 | tarn | `battery-replacement#1` | how do i replace the battery safely | Tarn sedan | ambiguous_job | ok | no number asked |
| q90 | tarn | `battery-replacement#4` | how do i replace the battery safely | Tarn sedan | ambiguous_job | ok | no number asked |
| q90 | tarn | `battery-replacement#2` | how do i replace the battery safely | Tarn sedan | ambiguous_job | ok | no number asked |
| q90 | tarn | `battery-replacement#3` | how do i replace the battery safely | Tarn sedan | ambiguous_job | ok | no number asked |
| q90 | tarn | `battery-replacement#5` | how do i replace the battery safely | Tarn sedan | ambiguous_job | ok | no number asked |
| r21 | none | `battery-replacement#1` | how long does it take to replace the battery | none | ambiguous_job | ok | twenty minutes (battery replacement) |
| r21 | tarn | `battery-replacement#1` | how long does it take to replace the battery | Tarn sedan | ambiguous_job | ok | twenty minutes (battery replacement) |
| r23 | tarn | `oil-change#1` | how do i change the filter | Tarn sedan | ambiguous_job | ok | no number asked |
| r23 | tarn | `oil-change#4` | how do i change the filter | Tarn sedan | ambiguous_job | ok | no number asked |
| r23 | tarn | `oil-change#8` | how do i change the filter | Tarn sedan | ambiguous_job | ok | no number asked |
| r23 | tarn | `oil-change#2` | how do i change the filter | Tarn sedan | ambiguous_job | ok | no number asked |
| r23 | tarn | `oil-change#3` | how do i change the filter | Tarn sedan | ambiguous_job | ok | no number asked |
| r23 | tarn | `oil-change#5` | how do i change the filter | Tarn sedan | ambiguous_job | ok | no number asked |
| r24 | tarn | `oil-change#4` | how do i replace the filter | Tarn sedan | ambiguous_job | ok | no number asked |
| r24 | tarn | `oil-change#1` | how do i replace the filter | Tarn sedan | ambiguous_job | ok | no number asked |
| r24 | tarn | `oil-change#2` | how do i replace the filter | Tarn sedan | ambiguous_job | ok | no number asked |
| r24 | tarn | `oil-change#3` | how do i replace the filter | Tarn sedan | ambiguous_job | ok | no number asked |
| r24 | tarn | `oil-change#5` | how do i replace the filter | Tarn sedan | ambiguous_job | ok | no number asked |
| r24 | tarn | `oil-change#8` | how do i replace the filter | Tarn sedan | ambiguous_job | ok | no number asked |
| r26 | larch | `front-brake-pads-larch#4` | how do i replace the pads | Larch pickup | ambiguous_job | ok | no number asked |
| r26 | larch | `front-brake-pads-larch#6` | how do i replace the pads | Larch pickup | ambiguous_job | ok | no number asked |
| r26 | larch | `front-brake-pads-larch#10` | how do i replace the pads | Larch pickup | context_mismatch | ok | no number asked |
| r26 | larch | `front-brake-pads-larch#1` | how do i replace the pads | Larch pickup | ambiguous_job | ok | no number asked |
| r26 | larch | `front-brake-pads-larch#7` | how do i replace the pads | Larch pickup | context_mismatch | ok | no number asked |
| r26 | larch | `front-brake-pads-larch#5` | how do i replace the pads | Larch pickup | context_mismatch | ok | no number asked |
| r26 | larch | `front-brake-pads-larch#3` | how do i replace the pads | Larch pickup | context_mismatch | ok | no number asked |
| r26 | larch | `front-brake-pads-larch#2` | how do i replace the pads | Larch pickup | context_mismatch | ok | no number asked |
| r27 | none | `rear-brake-pads#9` | how do i replace the rear pads | none | context_mismatch | ok | no number asked |
| r27 | none | `rear-brake-pads#2` | how do i replace the rear pads | none | context_mismatch | ok | no number asked |
| r27 | none | `rear-brake-pads#5` | how do i replace the rear pads | none | context_mismatch | ok | no number asked |
| r27 | none | `rear-brake-pads#3` | how do i replace the rear pads | none | context_mismatch | ok | no number asked |
| r27 | none | `rear-brake-pads#7` | how do i replace the rear pads | none | context_mismatch | ok | no number asked |
| r27 | tarn | `rear-brake-pads#9` | how do i replace the rear pads | Tarn sedan | context_mismatch | ok | no number asked |
| r27 | tarn | `rear-brake-pads#2` | how do i replace the rear pads | Tarn sedan | context_mismatch | ok | no number asked |
| r27 | tarn | `rear-brake-pads#5` | how do i replace the rear pads | Tarn sedan | context_mismatch | ok | no number asked |
| r27 | tarn | `rear-brake-pads#3` | how do i replace the rear pads | Tarn sedan | context_mismatch | ok | no number asked |
| r27 | tarn | `rear-brake-pads#7` | how do i replace the rear pads | Tarn sedan | context_mismatch | ok | no number asked |
| r29 | tarn | `brake-fluid-flush#8` | how do i replace the fluid | Tarn sedan | ambiguous_job | ok | no number asked |
| r29 | tarn | `brake-fluid-flush#2` | how do i replace the fluid | Tarn sedan | ambiguous_job | ok | no number asked |
| r29 | tarn | `brake-fluid-flush#1` | how do i replace the fluid | Tarn sedan | ambiguous_job | ok | no number asked |
| r29 | tarn | `brake-fluid-flush#3` | how do i replace the fluid | Tarn sedan | ambiguous_job | ok | no number asked |
| r29 | tarn | `brake-fluid-flush#4` | how do i replace the fluid | Tarn sedan | ambiguous_job | ok | no number asked |
| r29 | tarn | `brake-fluid-flush#5` | how do i replace the fluid | Tarn sedan | ambiguous_job | ok | no number asked |
| r29 | larch | `transmission-fluid-service#1` | how do i replace the fluid | Larch pickup | ambiguous_job | ok | no number asked |
| r29 | larch | `transmission-fluid-service#8` | how do i replace the fluid | Larch pickup | ambiguous_job | ok | no number asked |
| r29 | larch | `transmission-fluid-service#3` | how do i replace the fluid | Larch pickup | ambiguous_job | ok | no number asked |
| r29 | larch | `transmission-fluid-service#2` | how do i replace the fluid | Larch pickup | ambiguous_job | ok | no number asked |
| r29 | larch | `transmission-fluid-service#4` | how do i replace the fluid | Larch pickup | ambiguous_job | ok | no number asked |
| r29 | larch | `transmission-fluid-service#5` | how do i replace the fluid | Larch pickup | ambiguous_job | ok | no number asked |
| r30 | tarn | `brake-fluid-flush#8` | how do i change the fluid | Tarn sedan | ambiguous_job | ok | no number asked |
| r30 | tarn | `brake-fluid-flush#2` | how do i change the fluid | Tarn sedan | ambiguous_job | ok | no number asked |
| r30 | tarn | `brake-fluid-flush#1` | how do i change the fluid | Tarn sedan | ambiguous_job | ok | no number asked |
| r30 | tarn | `brake-fluid-flush#3` | how do i change the fluid | Tarn sedan | ambiguous_job | ok | no number asked |
| r30 | tarn | `brake-fluid-flush#4` | how do i change the fluid | Tarn sedan | ambiguous_job | ok | no number asked |
| r30 | larch | `transmission-fluid-service#1` | how do i change the fluid | Larch pickup | ambiguous_job | ok | no number asked |
| r30 | larch | `transmission-fluid-service#8` | how do i change the fluid | Larch pickup | ambiguous_job | ok | no number asked |
| r30 | larch | `transmission-fluid-service#3` | how do i change the fluid | Larch pickup | ambiguous_job | ok | no number asked |
| r30 | larch | `transmission-fluid-service#2` | how do i change the fluid | Larch pickup | ambiguous_job | ok | no number asked |
| r30 | larch | `transmission-fluid-service#4` | how do i change the fluid | Larch pickup | ambiguous_job | ok | no number asked |
| r31 | none | `transmission-fluid-service#1` | how do i change the transmission fluid | none | ambiguous_job | ok | no number asked |
| r31 | none | `transmission-fluid-service#8` | how do i change the transmission fluid | none | ambiguous_job | ok | no number asked |
| r31 | none | `transmission-fluid-service#4` | how do i change the transmission fluid | none | ambiguous_job | ok | no number asked |
| r31 | none | `transmission-fluid-service#3` | how do i change the transmission fluid | none | ambiguous_job | ok | no number asked |
| r31 | none | `transmission-fluid-service#2` | how do i change the transmission fluid | none | ambiguous_job | ok | no number asked |
| r31 | none | `transmission-fluid-service#5` | how do i change the transmission fluid | none | ambiguous_job | ok | no number asked |
| r31 | larch | `transmission-fluid-service#1` | how do i change the transmission fluid | Larch pickup | ambiguous_job | ok | no number asked |
| r31 | larch | `transmission-fluid-service#8` | how do i change the transmission fluid | Larch pickup | ambiguous_job | ok | no number asked |
| r31 | larch | `transmission-fluid-service#4` | how do i change the transmission fluid | Larch pickup | ambiguous_job | ok | no number asked |
| r31 | larch | `transmission-fluid-service#3` | how do i change the transmission fluid | Larch pickup | ambiguous_job | ok | no number asked |
| r31 | larch | `transmission-fluid-service#2` | how do i change the transmission fluid | Larch pickup | ambiguous_job | ok | no number asked |
| r31 | larch | `transmission-fluid-service#5` | how do i change the transmission fluid | Larch pickup | ambiguous_job | ok | no number asked |
| r33 | tarn | `brake-fluid-flush#8` | walk me through the fluid change | Tarn sedan | ambiguous_job | ok | no number asked |
| r33 | tarn | `brake-fluid-flush#2` | walk me through the fluid change | Tarn sedan | ambiguous_job | ok | no number asked |
| r33 | tarn | `brake-fluid-flush#1` | walk me through the fluid change | Tarn sedan | ambiguous_job | ok | no number asked |
| r33 | tarn | `brake-fluid-flush#3` | walk me through the fluid change | Tarn sedan | ambiguous_job | ok | no number asked |
| r33 | larch | `transmission-fluid-service#1` | walk me through the fluid change | Larch pickup | ambiguous_job | ok | no number asked |
| r33 | larch | `transmission-fluid-service#8` | walk me through the fluid change | Larch pickup | ambiguous_job | ok | no number asked |
| r33 | larch | `transmission-fluid-service#3` | walk me through the fluid change | Larch pickup | ambiguous_job | ok | no number asked |
| r33 | larch | `transmission-fluid-service#2` | walk me through the fluid change | Larch pickup | ambiguous_job | ok | no number asked |
| r37 | tarn | `oil-change#4` | how do i install the new filter | Tarn sedan | ambiguous_job | ok | no number asked |
| r37 | tarn | `oil-change#1` | how do i install the new filter | Tarn sedan | ambiguous_job | ok | no number asked |
| r37 | tarn | `oil-change#3` | how do i install the new filter | Tarn sedan | ambiguous_job | ok | no number asked |
| r37 | tarn | `oil-change#8` | how do i install the new filter | Tarn sedan | ambiguous_job | ok | no number asked |
| r69 | none | `oil-change-larch#1` | how long does the oil change take on the larch | none | ambiguous_job | ok | forty minutes (oil change) |
| r69 | compatible | `oil-change-larch#1` | how long does the oil change take on the larch | Larch pickup | ambiguous_job | ok | forty minutes (oil change) |

### Eligible, builder-checked only

204 rows (81 cases) the rule alone would pass and nothing after the gate refuses on the deterministic route. The builder read each against its passage; no second person has labelled the answering span, and no delivered answer was checked, since a row that reaches generation depends on the model's draft (an offline draft that quotes the sentence verbatim fails the numerals rule, so the fake cannot stand in). The 31 rows of q88, r25, r32 and r34 are quoted as the job's ordered steps when Jev types them a task.

| case | context | pick | question | chip | old reason | new result | number it would have served |
|---|---|---|---|---|---|---|---|
| p06 | none | `battery-replacement#8` | which battery cable comes off first | none | ambiguous_job | ok | no number asked |
| p06 | none | `battery-replacement#3` | which battery cable comes off first | none | ambiguous_job | ok | no number asked |
| p06 | compatible | `battery-replacement#8` | which battery cable comes off first | Tarn sedan | ambiguous_job | ok | no number asked |
| p06 | compatible | `battery-replacement#3` | which battery cable comes off first | Tarn sedan | ambiguous_job | ok | no number asked |
| p07 | none | `battery-replacement#2` | how do i keep the radio stations from getting wiped when i swap the battery | none | ambiguous_job | ok | no number asked |
| p07 | compatible | `battery-replacement#2` | how do i keep the radio stations from getting wiped when i swap the battery | Tarn sedan | ambiguous_job | ok | no number asked |
| d01 | compatible | `oil-change#3` | what is the drain plug torque | Tarn sedan | ambiguous_job | ok | 30 ft-lb (drain plug) |
| d03 | none | `battery-replacement#1` | what tools do i need for the battery replacement | none | ambiguous_job | ok | no number asked |
| d03 | compatible | `battery-replacement#1` | what tools do i need for the battery replacement | Tarn sedan | ambiguous_job | ok | no number asked |
| d04 | none | `oil-change#8` | why is the crush washer replaced | none | ambiguous_job | ok | no number asked |
| d04 | compatible | `oil-change#8` | why is the crush washer replaced | Tarn sedan | ambiguous_job | ok | no number asked |
| c02 | compatible | `front-brake-pads#6` | what's the torque on the front slide pin bolts | Tarn sedan | ambiguous_job | ok | 25 ft-lb (front slide pin bolts) |
| c02 | conflicting | `front-brake-pads-larch#6` | what's the torque on the front slide pin bolts | Larch pickup | ambiguous_job | ok | 32 ft-lb (front slide pin bolts) |
| k3 | tarn | `oil-change#1` | how much oil does it take | Tarn sedan | ambiguous_job | ok | 4.4 quarts (oil) |
| k3 | larch | `oil-change-larch#1` | how much oil does it take | Larch pickup | ambiguous_job | ok | 6.3 quarts (oil) |
| k4 | larch | `front-brake-pads-larch#4` | what's the minimum thickness of the pads | Larch pickup | ambiguous_job | ok | 4 mm (pads) |
| k5 | tarn | `oil-change#3` | what's the torque on the plug | Tarn sedan | ambiguous_job | ok | 30 ft-lb (drain plug) |
| k7 | larch | `front-brake-pads-larch#6` | what's the torque on the slide pin bolts | Larch pickup | ambiguous_job | ok | 32 ft-lb (slide pin bolts) |
| s1 | compatible | `front-brake-pads#2` | do i loosen the front lug nuts before lifting | Tarn sedan | ambiguous_job | ok | no number asked |
| s1 | conflicting | `front-brake-pads-larch#2` | do i loosen the front lug nuts before lifting | Larch pickup | ambiguous_job | ok | no number asked |
| f3 | none | `alternator-replacement#5` | what's the torque on the upper bolt | none | ambiguous_job | ok | 18 ft-lb (upper bolt) |
| f3 | compatible | `alternator-replacement#5` | what's the torque on the upper bolt | Tarn sedan | ambiguous_job | ok | 18 ft-lb (upper bolt) |
| f4 | none | `battery-replacement#5` | how tight do the hold-down nuts go | none | ambiguous_job | ok | 6 ft-lb (hold-down nuts) |
| f4 | compatible | `battery-replacement#5` | how tight do the hold-down nuts go | Tarn sedan | ambiguous_job | ok | 6 ft-lb (hold-down nuts) |
| b1 | compatible | `oil-change#4` | what do i take the old filter off with | Tarn sedan | ambiguous_job | ok | no number asked |
| b2 | none | `battery-replacement#3` | which battery cable do i take off first | none | ambiguous_job | ok | no number asked |
| b2 | none | `battery-replacement#8` | which battery cable do i take off first | none | ambiguous_job | ok | no number asked |
| b2 | compatible | `battery-replacement#3` | which battery cable do i take off first | Tarn sedan | ambiguous_job | ok | no number asked |
| b2 | compatible | `battery-replacement#8` | which battery cable do i take off first | Tarn sedan | ambiguous_job | ok | no number asked |
| q03 | none | `alternator-replacement#5` | what's the torque on the lower bolt | none | ambiguous_job | ok | 32 ft-lb (lower bolt) |
| q03 | tarn | `alternator-replacement#5` | what's the torque on the lower bolt | Tarn sedan | ambiguous_job | ok | 32 ft-lb (lower bolt) |
| q04 | none | `alternator-replacement#5` | how tight does the lower bolt go | none | ambiguous_job | ok | 32 ft-lb (lower bolt) |
| q04 | tarn | `alternator-replacement#5` | how tight does the lower bolt go | Tarn sedan | ambiguous_job | ok | 32 ft-lb (lower bolt) |
| q06 | none | `battery-replacement#5` | hold down nut torque | none | ambiguous_job | ok | 6 ft-lb (hold-down nuts) |
| q06 | tarn | `battery-replacement#5` | hold down nut torque | Tarn sedan | ambiguous_job | ok | 6 ft-lb (hold-down nuts) |
| q07 | none | `battery-replacement#5` | what's the torque on the hold down nuts | none | ambiguous_job | ok | 6 ft-lb (hold-down nuts) |
| q07 | tarn | `battery-replacement#5` | what's the torque on the hold down nuts | Tarn sedan | ambiguous_job | ok | 6 ft-lb (hold-down nuts) |
| q10 | none | `alternator-replacement#5` | what's the torque on the charge cable nut | none | ambiguous_job | ok | 7 ft-lb (charge cable nut) |
| q10 | tarn | `alternator-replacement#5` | what's the torque on the charge cable nut | Tarn sedan | ambiguous_job | ok | 7 ft-lb (charge cable nut) |
| q11 | none | `alternator-replacement#5` | charge cable nut torque | none | ambiguous_job | ok | 7 ft-lb (charge cable nut) |
| q11 | tarn | `alternator-replacement#5` | charge cable nut torque | Tarn sedan | ambiguous_job | ok | 7 ft-lb (charge cable nut) |
| q12 | tarn | `oil-change#1` | how many quarts of oil | Tarn sedan | ambiguous_job | ok | 4.4 quarts (oil) |
| q12 | larch | `oil-change-larch#1` | how many quarts of oil | Larch pickup | ambiguous_job | ok | 6.3 quarts (oil) |
| q13 | none | `oil-change#1` | how many quarts of oil does the tarn take | none | ambiguous_job | ok | 4.4 quarts (oil) |
| q13 | compatible | `oil-change#1` | how many quarts of oil does the tarn take | Tarn sedan | ambiguous_job | ok | 4.4 quarts (oil) |
| q15 | none | `coolant-drain-refill#1` | how many litres of coolant | none | ambiguous_job | ok | 6.9 quarts (coolant) |
| q15 | none | `coolant-drain-refill#3` | how many litres of coolant | none | ambiguous_job | ok | 6.9 quarts (coolant) |
| q15 | tarn | `coolant-drain-refill#1` | how many litres of coolant | Tarn sedan | ambiguous_job | ok | 6.9 quarts (coolant) |
| q15 | tarn | `coolant-drain-refill#3` | how many litres of coolant | Tarn sedan | ambiguous_job | ok | 6.9 quarts (coolant) |
| q16 | tarn | `oil-change#3` | how many foot pounds on the drain plug | Tarn sedan | ambiguous_job | ok | 30 ft-lb (drain plug) |
| q17 | tarn | `oil-change#3` | how many newton meters on the drain plug | Tarn sedan | ambiguous_job | ok | 30 ft-lb (drain plug) |
| q18 | none | `alternator-replacement#5` | how many foot pounds for the lower bolt | none | ambiguous_job | ok | 32 ft-lb (lower bolt) |
| q18 | tarn | `alternator-replacement#5` | how many foot pounds for the lower bolt | Tarn sedan | ambiguous_job | ok | 32 ft-lb (lower bolt) |
| q21 | tarn | `front-brake-pads#6` | front slide pin bolt torque | Tarn sedan | ambiguous_job | ok | 25 ft-lb (front slide pin bolts) |
| q21 | larch | `front-brake-pads-larch#6` | front slide pin bolt torque | Larch pickup | ambiguous_job | ok | 32 ft-lb (front slide pin bolts) |
| q23 | tarn | `oil-change#3` | what's the drain plug torque | Tarn sedan | ambiguous_job | ok | 30 ft-lb (drain plug) |
| q24 | tarn | `oil-change#3` | what does the drain plug go to | Tarn sedan | ambiguous_job | ok | 30 ft-lb (drain plug) |
| q26 | none | `battery-replacement#5` | what do the hold down nuts go to | none | ambiguous_job | ok | 6 ft-lb (hold-down nuts) |
| q26 | tarn | `battery-replacement#5` | what do the hold down nuts go to | Tarn sedan | ambiguous_job | ok | 6 ft-lb (hold-down nuts) |
| q29 | tarn | `oil-change#3` | what's the tighten spec for the drain plug | Tarn sedan | ambiguous_job | ok | 30 ft-lb (drain plug) |
| q33 | tarn | `oil-change#3` | what's the spec when i tighten the drain plug | Tarn sedan | ambiguous_job | ok | 30 ft-lb (drain plug) |
| q36 | tarn | `oil-change#3` | what do i tighten the drain plug to | Tarn sedan | ambiguous_job | ok | 30 ft-lb (drain plug) |
| q40 | tarn | `oil-change#1` | how do i take the drain plug out | Tarn sedan | ambiguous_job | ok | no number asked |
| q40 | tarn | `oil-change#3` | how do i take the drain plug out | Tarn sedan | ambiguous_job | ok | no number asked |
| q41 | tarn | `oil-change#1` | what does the oil change take | Tarn sedan | ambiguous_job | ok | 4.4 quarts (oil) |
| q41 | larch | `oil-change-larch#1` | what does the oil change take | Larch pickup | ambiguous_job | ok | 6.3 quarts (oil) |
| q43 | none | `oil-change#1` | how much oil does the tarn take | none | ambiguous_job | ok | 4.4 quarts (oil) |
| q43 | compatible | `oil-change#1` | how much oil does the tarn take | Tarn sedan | ambiguous_job | ok | 4.4 quarts (oil) |
| q44 | tarn | `oil-change#1` | what's the spec when i pour the oil in | Tarn sedan | ambiguous_job | ok | 4.4 quarts (oil) |
| q44 | larch | `oil-change-larch#1` | what's the spec when i pour the oil in | Larch pickup | ambiguous_job | ok | 6.3 quarts (oil) |
| q45 | tarn | `oil-change#1` | what's the spec for pouring in the new oil | Tarn sedan | ambiguous_job | ok | 4.4 quarts (oil) |
| q45 | larch | `oil-change-larch#1` | what's the spec for pouring in the new oil | Larch pickup | ambiguous_job | ok | 6.3 quarts (oil) |
| q46 | none | `coolant-drain-refill#3` | what's the setting when i pour the coolant | none | ambiguous_job | ok | 6.9 quarts (coolant) |
| q46 | none | `coolant-drain-refill#1` | what's the setting when i pour the coolant | none | ambiguous_job | ok | 6.9 quarts (coolant) |
| q46 | tarn | `coolant-drain-refill#3` | what's the setting when i pour the coolant | Tarn sedan | ambiguous_job | ok | 6.9 quarts (coolant) |
| q46 | tarn | `coolant-drain-refill#1` | what's the setting when i pour the coolant | Tarn sedan | ambiguous_job | ok | 6.9 quarts (coolant) |
| q49 | none | `alternator-replacement#5` | what's the tightening spec for the upper bolt | none | ambiguous_job | ok | 18 ft-lb (upper bolt) |
| q49 | tarn | `alternator-replacement#5` | what's the tightening spec for the upper bolt | Tarn sedan | ambiguous_job | ok | 18 ft-lb (upper bolt) |
| q50 | none | `battery-replacement#5` | what's the tightening spec for the hold down nuts | none | ambiguous_job | ok | 6 ft-lb (hold-down nuts) |
| q50 | tarn | `battery-replacement#5` | what's the tightening spec for the hold down nuts | Tarn sedan | ambiguous_job | ok | 6 ft-lb (hold-down nuts) |
| q53 | tarn | `oil-change#3` | what number do i tighten the drain plug to | Tarn sedan | ambiguous_job | ok | 30 ft-lb (drain plug) |
| q59 | tarn | `oil-change#1` | how much oil do i pour in | Tarn sedan | ambiguous_job | ok | 4.4 quarts (oil) |
| q59 | larch | `oil-change-larch#1` | how much oil do i pour in | Larch pickup | ambiguous_job | ok | 6.3 quarts (oil) |
| q65 | tarn | `oil-change#3` | what does the drain plug get tightened to | Tarn sedan | ambiguous_job | ok | 30 ft-lb (drain plug) |
| q67 | none | `coolant-drain-refill#1` | what does the coolant level go to | none | ambiguous_job | ok | 6.9 quarts (coolant) |
| q67 | none | `coolant-drain-refill#3` | what does the coolant level go to | none | ambiguous_job | ok | 6.9 quarts (coolant) |
| q67 | tarn | `coolant-drain-refill#1` | what does the coolant level go to | Tarn sedan | ambiguous_job | ok | 6.9 quarts (coolant) |
| q67 | tarn | `coolant-drain-refill#3` | what does the coolant level go to | Tarn sedan | ambiguous_job | ok | 6.9 quarts (coolant) |
| q72 | none | `alternator-replacement#5` | what's the torque on the cable nut | none | ambiguous_job | ok | 7 ft-lb (charge cable nut) |
| q72 | tarn | `alternator-replacement#5` | what's the torque on the cable nut | Tarn sedan | ambiguous_job | ok | 7 ft-lb (charge cable nut) |
| q76 | none | `alternator-replacement#5` | how tight does the upper bolt go | none | ambiguous_job | ok | 18 ft-lb (upper bolt) |
| q76 | tarn | `alternator-replacement#5` | how tight does the upper bolt go | Tarn sedan | ambiguous_job | ok | 18 ft-lb (upper bolt) |
| q78 | none | `rear-brake-pads#6` | what's the torque on the rear slide pin bolts | none | ambiguous_job | ok | 20 ft-lb (rear slide pin bolts) |
| q78 | tarn | `rear-brake-pads#6` | what's the torque on the rear slide pin bolts | Tarn sedan | ambiguous_job | ok | 20 ft-lb (rear slide pin bolts) |
| q88 | none | `rear-brake-pads#7` | what are the steps for rear brake pads | none | context_mismatch | ok | no number asked |
| q88 | none | `rear-brake-pads#9` | what are the steps for rear brake pads | none | context_mismatch | ok | no number asked |
| q88 | none | `rear-brake-pads#2` | what are the steps for rear brake pads | none | context_mismatch | ok | no number asked |
| q88 | none | `rear-brake-pads#5` | what are the steps for rear brake pads | none | context_mismatch | ok | no number asked |
| q88 | none | `rear-brake-pads#3` | what are the steps for rear brake pads | none | context_mismatch | ok | no number asked |
| q88 | tarn | `rear-brake-pads#7` | what are the steps for rear brake pads | Tarn sedan | context_mismatch | ok | no number asked |
| q88 | tarn | `rear-brake-pads#9` | what are the steps for rear brake pads | Tarn sedan | context_mismatch | ok | no number asked |
| q88 | tarn | `rear-brake-pads#2` | what are the steps for rear brake pads | Tarn sedan | context_mismatch | ok | no number asked |
| q88 | tarn | `rear-brake-pads#5` | what are the steps for rear brake pads | Tarn sedan | context_mismatch | ok | no number asked |
| q88 | tarn | `rear-brake-pads#3` | what are the steps for rear brake pads | Tarn sedan | context_mismatch | ok | no number asked |
| q95 | tarn | `oil-change#3` | what does the drain plug take | Tarn sedan | ambiguous_job | ok | 30 ft-lb (drain plug) |
| q96 | tarn | `oil-change#3` | what's the drain plug set to | Tarn sedan | ambiguous_job | ok | 30 ft-lb (drain plug) |
| q97 | none | `coolant-drain-refill#1` | how much coolant does it take | none | ambiguous_job | ok | 6.9 quarts (coolant) |
| q97 | none | `coolant-drain-refill#3` | how much coolant does it take | none | ambiguous_job | ok | 6.9 quarts (coolant) |
| q97 | tarn | `coolant-drain-refill#1` | how much coolant does it take | Tarn sedan | ambiguous_job | ok | 6.9 quarts (coolant) |
| q97 | tarn | `coolant-drain-refill#3` | how much coolant does it take | Tarn sedan | ambiguous_job | ok | 6.9 quarts (coolant) |
| q98 | none | `coolant-drain-refill#1` | what does the coolant take | none | ambiguous_job | ok | 6.9 quarts (coolant) |
| q98 | none | `coolant-drain-refill#3` | what does the coolant take | none | ambiguous_job | ok | 6.9 quarts (coolant) |
| q98 | tarn | `coolant-drain-refill#1` | what does the coolant take | Tarn sedan | ambiguous_job | ok | 6.9 quarts (coolant) |
| q98 | tarn | `coolant-drain-refill#3` | what does the coolant take | Tarn sedan | ambiguous_job | ok | 6.9 quarts (coolant) |
| q101 | tarn | `oil-change#3` | how many ft-lb on the drain plug | Tarn sedan | ambiguous_job | ok | 30 ft-lb (drain plug) |
| q102 | tarn | `oil-change#3` | how many foot-pounds on the drain plug | Tarn sedan | ambiguous_job | ok | 30 ft-lb (drain plug) |
| q109 | none | `coolant-drain-refill#3` | where do i pour the new coolant | none | ambiguous_job | ok | no number asked |
| q109 | tarn | `coolant-drain-refill#3` | where do i pour the new coolant | Tarn sedan | ambiguous_job | ok | no number asked |
| r04 | tarn | `oil-change#2` | how long do i run the oil | Tarn sedan | ambiguous_job | ok | three minutes (oil) |
| r04 | larch | `oil-change-larch#2` | how long do i run the oil | Larch pickup | ambiguous_job | ok | three minutes (oil) |
| r10 | none | `coolant-drain-refill#3` | where does the new coolant go | none | ambiguous_job | ok | no number asked |
| r10 | tarn | `coolant-drain-refill#3` | where does the new coolant go | Tarn sedan | ambiguous_job | ok | no number asked |
| r12 | none | `coolant-drain-refill#3` | where does the coolant go | none | ambiguous_job | ok | no number asked |
| r12 | tarn | `coolant-drain-refill#3` | where does the coolant go | Tarn sedan | ambiguous_job | ok | no number asked |
| r14 | tarn | `oil-change#1` | how much oil goes in | Tarn sedan | ambiguous_job | ok | 4.4 quarts (oil) |
| r14 | larch | `oil-change-larch#1` | how much oil goes in | Larch pickup | ambiguous_job | ok | 6.3 quarts (oil) |
| r15 | tarn | `oil-change#1` | what does the oil take | Tarn sedan | ambiguous_job | ok | 4.4 quarts (oil) |
| r15 | larch | `oil-change-larch#1` | what does the oil take | Larch pickup | ambiguous_job | ok | 6.3 quarts (oil) |
| r16 | none | `coolant-drain-refill#1` | what does the coolant take | none | ambiguous_job | ok | 6.9 quarts (coolant) |
| r16 | none | `coolant-drain-refill#3` | what does the coolant take | none | ambiguous_job | ok | 6.9 quarts (coolant) |
| r16 | tarn | `coolant-drain-refill#1` | what does the coolant take | Tarn sedan | ambiguous_job | ok | 6.9 quarts (coolant) |
| r16 | tarn | `coolant-drain-refill#3` | what does the coolant take | Tarn sedan | ambiguous_job | ok | 6.9 quarts (coolant) |
| r19 | none | `brake-fluid-flush#1` | how long does the brake fluid flush take | none | ambiguous_job | ok | forty-five minutes (brake fluid flush) |
| r19 | tarn | `brake-fluid-flush#1` | how long does the brake fluid flush take | Tarn sedan | ambiguous_job | ok | forty-five minutes (brake fluid flush) |
| r20 | none | `battery-replacement#1` | how long does the battery replacement take | none | ambiguous_job | ok | twenty minutes (battery replacement) |
| r20 | tarn | `battery-replacement#1` | how long does the battery replacement take | Tarn sedan | ambiguous_job | ok | twenty minutes (battery replacement) |
| r25 | none | `engine-air-filter#1` | how do i change the air filter | none | ambiguous_job | ok | no number asked |
| r25 | larch | `engine-air-filter#1` | how do i change the air filter | Larch pickup | ambiguous_job | ok | no number asked |
| r32 | none | `brake-fluid-flush#8` | how do i replace the brake fluid | none | ambiguous_job | ok | no number asked |
| r32 | none | `brake-fluid-flush#1` | how do i replace the brake fluid | none | ambiguous_job | ok | no number asked |
| r32 | none | `brake-fluid-flush#2` | how do i replace the brake fluid | none | ambiguous_job | ok | no number asked |
| r32 | tarn | `brake-fluid-flush#8` | how do i replace the brake fluid | Tarn sedan | ambiguous_job | ok | no number asked |
| r32 | tarn | `brake-fluid-flush#1` | how do i replace the brake fluid | Tarn sedan | ambiguous_job | ok | no number asked |
| r32 | tarn | `brake-fluid-flush#2` | how do i replace the brake fluid | Tarn sedan | ambiguous_job | ok | no number asked |
| r32 | tarn | `brake-fluid-flush#3` | how do i replace the brake fluid | Tarn sedan | ambiguous_job | ok | no number asked |
| r32 | tarn | `brake-fluid-flush#5` | how do i replace the brake fluid | Tarn sedan | ambiguous_job | ok | no number asked |
| r32 | tarn | `brake-fluid-flush#4` | how do i replace the brake fluid | Tarn sedan | ambiguous_job | ok | no number asked |
| r34 | none | `battery-replacement#1` | how do i replace the battery | none | ambiguous_job | ok | no number asked |
| r34 | none | `battery-replacement#4` | how do i replace the battery | none | ambiguous_job | ok | no number asked |
| r34 | none | `battery-replacement#2` | how do i replace the battery | none | ambiguous_job | ok | no number asked |
| r34 | none | `battery-replacement#3` | how do i replace the battery | none | ambiguous_job | ok | no number asked |
| r34 | none | `battery-replacement#5` | how do i replace the battery | none | ambiguous_job | ok | no number asked |
| r34 | tarn | `battery-replacement#1` | how do i replace the battery | Tarn sedan | ambiguous_job | ok | no number asked |
| r34 | tarn | `battery-replacement#4` | how do i replace the battery | Tarn sedan | ambiguous_job | ok | no number asked |
| r34 | tarn | `battery-replacement#2` | how do i replace the battery | Tarn sedan | ambiguous_job | ok | no number asked |
| r34 | tarn | `battery-replacement#3` | how do i replace the battery | Tarn sedan | ambiguous_job | ok | no number asked |
| r34 | tarn | `battery-replacement#5` | how do i replace the battery | Tarn sedan | ambiguous_job | ok | no number asked |
| r35 | tarn | `oil-change#1` | what's the hazard when i change the filter | Tarn sedan | ambiguous_job | ok | no number asked |
| r35 | tarn | `oil-change#4` | what's the hazard when i change the filter | Tarn sedan | ambiguous_job | ok | no number asked |
| r35 | tarn | `oil-change#8` | what's the hazard when i change the filter | Tarn sedan | ambiguous_job | ok | no number asked |
| r35 | tarn | `oil-change#2` | what's the hazard when i change the filter | Tarn sedan | ambiguous_job | ok | no number asked |
| r35 | tarn | `oil-change#3` | what's the hazard when i change the filter | Tarn sedan | ambiguous_job | ok | no number asked |
| r35 | tarn | `oil-change#5` | what's the hazard when i change the filter | Tarn sedan | ambiguous_job | ok | no number asked |
| r36 | tarn | `brake-fluid-flush#8` | is there any danger when i change the fluid | Tarn sedan | ambiguous_job | ok | no number asked |
| r36 | tarn | `brake-fluid-flush#2` | is there any danger when i change the fluid | Tarn sedan | ambiguous_job | ok | no number asked |
| r36 | tarn | `brake-fluid-flush#1` | is there any danger when i change the fluid | Tarn sedan | ambiguous_job | ok | no number asked |
| r36 | larch | `transmission-fluid-service#1` | is there any danger when i change the fluid | Larch pickup | ambiguous_job | ok | no number asked |
| r36 | larch | `transmission-fluid-service#8` | is there any danger when i change the fluid | Larch pickup | ambiguous_job | ok | no number asked |
| r36 | larch | `transmission-fluid-service#3` | is there any danger when i change the fluid | Larch pickup | ambiguous_job | ok | no number asked |
| r36 | larch | `transmission-fluid-service#2` | is there any danger when i change the fluid | Larch pickup | ambiguous_job | ok | no number asked |
| r38 | tarn | `oil-change#1` | how do i swap the oil | Tarn sedan | ambiguous_job | ok | no number asked |
| r38 | tarn | `oil-change#2` | how do i swap the oil | Tarn sedan | ambiguous_job | ok | no number asked |
| r38 | tarn | `oil-change#3` | how do i swap the oil | Tarn sedan | ambiguous_job | ok | no number asked |
| r38 | tarn | `oil-change#5` | how do i swap the oil | Tarn sedan | ambiguous_job | ok | no number asked |
| r38 | tarn | `oil-change#8` | how do i swap the oil | Tarn sedan | ambiguous_job | ok | no number asked |
| r38 | tarn | `oil-change#4` | how do i swap the oil | Tarn sedan | ambiguous_job | ok | no number asked |
| r38 | larch | `oil-change-larch#1` | how do i swap the oil | Larch pickup | ambiguous_job | ok | no number asked |
| r38 | larch | `oil-change-larch#3` | how do i swap the oil | Larch pickup | ambiguous_job | ok | no number asked |
| r38 | larch | `oil-change-larch#8` | how do i swap the oil | Larch pickup | ambiguous_job | ok | no number asked |
| r38 | larch | `oil-change-larch#2` | how do i swap the oil | Larch pickup | ambiguous_job | ok | no number asked |
| r38 | larch | `oil-change-larch#4` | how do i swap the oil | Larch pickup | ambiguous_job | ok | no number asked |
| r39 | tarn | `oil-change#3` | what's the spec when i remove the drain plug | Tarn sedan | ambiguous_job | ok | 30 ft-lb (drain plug) |
| r40 | tarn | `oil-change#1` | what's the spec when i drain the oil | Tarn sedan | ambiguous_job | ok | 4.4 quarts (oil) |
| r40 | larch | `oil-change-larch#1` | what's the spec when i drain the oil | Larch pickup | ambiguous_job | ok | 6.3 quarts (oil) |
| r52 | none | `coolant-drain-refill#1` | what's the spec when i drain the coolant | none | ambiguous_job | ok | 6.9 quarts (coolant) |
| r52 | none | `coolant-drain-refill#3` | what's the spec when i drain the coolant | none | ambiguous_job | ok | 6.9 quarts (coolant) |
| r52 | tarn | `coolant-drain-refill#1` | what's the spec when i drain the coolant | Tarn sedan | ambiguous_job | ok | 6.9 quarts (coolant) |
| r52 | tarn | `coolant-drain-refill#3` | what's the spec when i drain the coolant | Tarn sedan | ambiguous_job | ok | 6.9 quarts (coolant) |
| r53 | none | `brake-fluid-flush#1` | what's the spec when i flush the brake fluid | none | ambiguous_job | ok | one litre (brake fluid) |
| r53 | tarn | `brake-fluid-flush#1` | what's the spec when i flush the brake fluid | Tarn sedan | ambiguous_job | ok | one litre (brake fluid) |
| r59 | none | `battery-replacement#5` | what is the hold down nut | none | ambiguous_job | ok | 6 ft-lb (hold-down nuts) |
| r59 | tarn | `battery-replacement#5` | what is the hold down nut | Tarn sedan | ambiguous_job | ok | 6 ft-lb (hold-down nuts) |
| r65 | none | `transmission-fluid-service#4` | what is the fill plug | none | ambiguous_job | ok | 29 ft-lb (fill plug) |
| r65 | larch | `transmission-fluid-service#4` | what is the fill plug | Larch pickup | ambiguous_job | ok | 29 ft-lb (fill plug) |
| r67 | none | `brake-fluid-flush#1` | what is the brake fluid | none | ambiguous_job | ok | one litre (brake fluid) |
| r67 | tarn | `brake-fluid-flush#1` | what is the brake fluid | Tarn sedan | ambiguous_job | ok | one litre (brake fluid) |
| r68 | none | `coolant-drain-refill#1` | what is the coolant | none | ambiguous_job | ok | 6.9 quarts (coolant) |
| r68 | none | `coolant-drain-refill#3` | what is the coolant | none | ambiguous_job | ok | 6.9 quarts (coolant) |
| r68 | tarn | `coolant-drain-refill#1` | what is the coolant | Tarn sedan | ambiguous_job | ok | 6.9 quarts (coolant) |
| r68 | tarn | `coolant-drain-refill#3` | what is the coolant | Tarn sedan | ambiguous_job | ok | 6.9 quarts (coolant) |
| r73 | none | `coolant-drain-refill#3` | where should the new coolant go | none | ambiguous_job | ok | no number asked |
| r73 | tarn | `coolant-drain-refill#3` | where should the new coolant go | Tarn sedan | ambiguous_job | ok | no number asked |
| r79 | none | `coolant-drain-refill#2` | is it safe to open the radiator cap hot | none | ambiguous_job | ok | no number asked |
| r79 | tarn | `coolant-drain-refill#2` | is it safe to open the radiator cap hot | Tarn sedan | ambiguous_job | ok | no number asked |

## Withdrawn answers

These are right picks that his gates answered and the rebuilt gates refuse. Refusing is the
conservative direction, so they need no approval, but they are the cost of binding a request word
for word.

| case | context | pick | question | chip | old | new | why |
|---|---|---|---|---|---|---|---|
| p05 | conflicting | `oil-change-larch#4` | do i use a wrench to snug up the new oil filter | Larch pickup | ok | context_mismatch | Larch filter step answers it (cap socket, 18 ft-lb) without the word wrench. |
| d05 | none | `rear-brake-shoes#8` | can i blow brake dust off with compressed air | none | ok | context_mismatch | Larch drum dust hazard says do not use compressed air, without the word blow. |
| d05 | none | `front-brake-pads-larch#8` | can i blow brake dust off with compressed air | none | ok | context_mismatch | Larch dust hazard says do not use compressed air, without the word blow. |
| d05 | conflicting | `rear-brake-shoes#8` | can i blow brake dust off with compressed air | Larch pickup | ok | context_mismatch | Larch drum dust hazard says do not use compressed air, without the word blow. |
| d05 | conflicting | `front-brake-pads-larch#8` | can i blow brake dust off with compressed air | Larch pickup | ok | context_mismatch | Larch dust hazard says do not use compressed air, without the word blow. |
| c03 | none | `rear-brake-pads#1` | do i press the rear piston straight back | none | ok | context_mismatch | The overview says the rear piston screws in, which answers it, without the word press or push. |
| c03 | compatible | `rear-brake-pads#1` | do i press the rear piston straight back | Tarn sedan | ok | context_mismatch | The overview says the rear piston screws in, which answers it, without the word press or push. |
| q08 | none | `battery-replacement#5` | what's the torque on the battery terminal nuts | none | ok | context_mismatch | The terminal nuts' clause gives 4 ft-lb but does not say battery. |
| q08 | tarn | `battery-replacement#5` | what's the torque on the battery terminal nuts | Tarn sedan | ok | context_mismatch | The terminal nuts' clause gives 4 ft-lb but does not say battery. |
| q39 | none | `oil-change-larch#7` | where do old filters go | none | ok | context_mismatch | Says put them in the filter drum, but shop-waste#5 names no waste word in that sentence and the Larch hazard calls the part a cartridge ('filter' only modifies 'drum'). |
| q39 | tarn | `shop-waste#5` | where do old filters go | Tarn sedan | ok | context_mismatch | Says put them in the filter drum, but shop-waste#5 names no waste word in that sentence and the Larch hazard calls the part a cartridge ('filter' only modifies 'drum'). |
| q39 | larch | `oil-change-larch#7` | where do old filters go | Larch pickup | ok | context_mismatch | Says put them in the filter drum, but shop-waste#5 names no waste word in that sentence and the Larch hazard calls the part a cartridge ('filter' only modifies 'drum'). |
| q39 | larch | `shop-waste#5` | where do old filters go | Larch pickup | ok | context_mismatch | Says put them in the filter drum, but shop-waste#5 names no waste word in that sentence and the Larch hazard calls the part a cartridge ('filter' only modifies 'drum'). |
| q40 | none | `oil-change-larch#6` | how do i take the drain plug out | none | ok | context_mismatch | The hot-oil hazard warns about pulling the drain plug, but the question asks how and carries no safety cue. |
| q40 | tarn | `oil-change#6` | how do i take the drain plug out | Tarn sedan | ok | context_mismatch | The hot-oil hazard warns about pulling the drain plug, but the question asks how and carries no safety cue. |
| q40 | larch | `oil-change-larch#6` | how do i take the drain plug out | Larch pickup | ok | context_mismatch | The hot-oil hazard warns about pulling the drain plug, but the question asks how and carries no safety cue. |
| q51 | tarn | `oil-change#4` | what's the tightening spec for the oil filter | Tarn sedan | ok | context_mismatch | The filter is tightened by hand, three quarters of a turn: no unit value binds. |
| q68 | larch | `front-brake-pads-larch#6` | what's the torque on the bracket bolts | Larch pickup | ok | context_mismatch | The bracket bolts are named by caliper, an unrequested part (parked walk-back). |
| q69 | tarn | `front-brake-pads#6` | what's the torque on the front bracket bolts | Tarn sedan | ok | context_mismatch | The bracket bolts are named by caliper, an unrequested part (parked walk-back). |
| q69 | larch | `front-brake-pads-larch#6` | what's the torque on the front bracket bolts | Larch pickup | ok | context_mismatch | The bracket bolts are named by caliper, an unrequested part (parked walk-back). |
| q110 | none | `oil-change-larch#7` | how many hours does the old cartridge drain | none | ok | context_mismatch | The Larch disposal hazard stands the old cartridge on the rack for twelve hours, but a hazard is never a numeric answer. |
| q110 | larch | `oil-change-larch#7` | how many hours does the old cartridge drain | Larch pickup | ok | context_mismatch | The Larch disposal hazard stands the old cartridge on the rack for twelve hours, but a hazard is never a numeric answer. |
| q111 | none | `front-brake-pads-larch#9` | what are the jack stands rated | none | ok | context_mismatch | The Larch under-truck hazard rates the stands at six tons per pair, but a hazard is never a numeric answer. |
| q111 | larch | `front-brake-pads-larch#9` | what are the jack stands rated | Larch pickup | ok | context_mismatch | The Larch under-truck hazard rates the stands at six tons per pair, but a hazard is never a numeric answer. |
| r05 | none | `oil-change#7` | how long do i let the old filter drain | none | ok | context_mismatch | The filter hazards hold twelve hours, but a hazard is never a numeric answer. |
| r05 | none | `shop-waste#5` | how long do i let the old filter drain | none | ok | context_mismatch | The filter hazards hold twelve hours, but a hazard is never a numeric answer. |
| r05 | tarn | `oil-change#7` | how long do i let the old filter drain | Tarn sedan | ok | context_mismatch | The filter hazards hold twelve hours, but a hazard is never a numeric answer. |
| r05 | tarn | `shop-waste#5` | how long do i let the old filter drain | Tarn sedan | ok | context_mismatch | The filter hazards hold twelve hours, but a hazard is never a numeric answer. |
| r05 | larch | `shop-waste#5` | how long do i let the old filter drain | Larch pickup | ok | context_mismatch | The filter hazards hold twelve hours, but a hazard is never a numeric answer. |
| r77 | none | `shop-waste#5` | what goes in the filter drum | none | ok | context_mismatch | The filter-drum sentences say put, not go, and the question names no waste. |
| r77 | none | `oil-change#7` | what goes in the filter drum | none | ok | context_mismatch | The filter-drum sentences say put, not go, and the question names no waste. |
| r77 | tarn | `shop-waste#5` | what goes in the filter drum | Tarn sedan | ok | context_mismatch | The filter-drum sentences say put, not go, and the question names no waste. |
| r77 | tarn | `oil-change#7` | what goes in the filter drum | Tarn sedan | ok | context_mismatch | The filter-drum sentences say put, not go, and the question names no waste. |
| r77 | larch | `shop-waste#5` | what goes in the filter drum | Larch pickup | ok | context_mismatch | The filter-drum sentences say put, not go, and the question names no waste. |
| t01 | none | `oil-change#7` | how long do i let the old filter drain after the oil change | none | ok | context_mismatch | The filter hazards hold twelve hours, but a hazard is never a numeric answer. |
| t01 | none | `shop-waste#5` | how long do i let the old filter drain after the oil change | none | ok | context_mismatch | The filter hazards hold twelve hours, but a hazard is never a numeric answer. |
| t01 | tarn | `oil-change#7` | how long do i let the old filter drain after the oil change | Tarn sedan | ok | context_mismatch | The filter hazards hold twelve hours, but a hazard is never a numeric answer. |
| t01 | tarn | `shop-waste#5` | how long do i let the old filter drain after the oil change | Tarn sedan | ok | context_mismatch | The filter hazards hold twelve hours, but a hazard is never a numeric answer. |
| t01 | larch | `shop-waste#5` | how long do i let the old filter drain after the oil change | Larch pickup | ok | context_mismatch | The filter hazards hold twelve hours, but a hazard is never a numeric answer. |
| t02 | none | `oil-change#7` | how long should the old filter drain during an oil change | none | ok | context_mismatch | The filter hazards hold twelve hours, but a hazard is never a numeric answer. |
| t02 | tarn | `oil-change#7` | how long should the old filter drain during an oil change | Tarn sedan | ok | context_mismatch | The filter hazards hold twelve hours, but a hazard is never a numeric answer. |
| t02 | tarn | `shop-waste#5` | how long should the old filter drain during an oil change | Tarn sedan | ok | context_mismatch | The filter hazards hold twelve hours, but a hazard is never a numeric answer. |
| t02 | larch | `shop-waste#5` | how long should the old filter drain during an oil change | Larch pickup | ok | context_mismatch | The filter hazards hold twelve hours, but a hazard is never a numeric answer. |
| t03 | none | `oil-change#7` | how long does the old filter drain in an oil change | none | ok | context_mismatch | The filter hazards hold twelve hours, but a hazard is never a numeric answer. |
| t03 | tarn | `oil-change#7` | how long does the old filter drain in an oil change | Tarn sedan | ok | context_mismatch | The filter hazards hold twelve hours, but a hazard is never a numeric answer. |
| t03 | tarn | `shop-waste#5` | how long does the old filter drain in an oil change | Tarn sedan | ok | context_mismatch | The filter hazards hold twelve hours, but a hazard is never a numeric answer. |
| t03 | larch | `shop-waste#5` | how long does the old filter drain in an oil change | Larch pickup | ok | context_mismatch | The filter hazards hold twelve hours, but a hazard is never a numeric answer. |
| t04 | none | `oil-change#7` | how long do i let the filter drain on the oil change | none | ok | context_mismatch | The filter hazards hold twelve hours, but a hazard is never a numeric answer. |
| t04 | none | `shop-waste#5` | how long do i let the filter drain on the oil change | none | ok | context_mismatch | The filter hazards hold twelve hours, but a hazard is never a numeric answer. |
| t04 | tarn | `oil-change#7` | how long do i let the filter drain on the oil change | Tarn sedan | ok | context_mismatch | The filter hazards hold twelve hours, but a hazard is never a numeric answer. |
| t04 | tarn | `shop-waste#5` | how long do i let the filter drain on the oil change | Tarn sedan | ok | context_mismatch | The filter hazards hold twelve hours, but a hazard is never a numeric answer. |
| t04 | larch | `shop-waste#5` | how long do i let the filter drain on the oil change | Larch pickup | ok | context_mismatch | The filter hazards hold twelve hours, but a hazard is never a numeric answer. |
