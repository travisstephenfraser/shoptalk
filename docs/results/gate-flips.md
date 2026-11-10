# Gate flips: rebuilt context gates against Patrick's

2026-11-09, Task 4 of the ShopTalk web-app plan, revised after four rounds of review the same day. This file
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

`tests/test_gates.py` replays `tests/fixtures/gate_cases.jsonl`, which has 5,300 rows:

- the 25 first_signal cases: their gold ids, the empty-gold rows, and every top-12 pick of each context, including same-document distractors;
- the 7 confusers that `evals/confusers.py` generates;
- 3 cases with a vehicle said aloud;
- 3 cases written to catch planted errors: sentence-level side, a socket size read as a length, and a caliper credited with its bracket bolts' torque;
- 8 cases from the first review rounds: a bare "bolts" or "nuts" (f1, f2), one sentence holding two fastener values (f3 upper bolt, f4 hold-down nuts, f5 terminal nuts), a unit after "how many" (a1), and "take … off" as an operation (b1, b2);
- 111 review probes (q01 to q111): every question the round-2 and round-3 reviewers ran (fastener naming, units after "how many", "go to" and "pour" phrasings, whole-job durations, "what is the <part>", disposal questions, hazard questions), plus two written for the first backstop (a hazard's duration and a hazard's weight beside the asked part), each with no chip, the Tarn chip and the Larch chip.

Each case runs with no chip, a compatible chip and a conflicting one. Patrick's gates take no chip, so for them the chip is said aloud ("... on the tarn sedan"). The expectations were written by hand from the corpus text, per case. The `mechanic` field says whether a careful mechanic would accept the pick, and the `note` fields mark where the mechanic would answer but the gate refuses.

What a pick must show depends on the question:

- **A question that asks for a number** needs a value of the asked kind in a clause that names every requested part and modifier. When in doubt a question that names no quantity is treated as numeric: a spec word ("spec", "setting", "value", "rating", "number"), "set to" and "be at" count whatever else the question says; "take" (unless "take off/out") and "what is/are the <part>" count when the question names no operation; "go to" and "goes to" count in the fill sense (below). A unit after "how many" ("foot pounds", "quarts") names the kind; it is not a count. A number for a bare "bolts" or "nuts" is refused, since the question does not say which, and a picked chunk that gives the asked fastener two values the question does not choose between is ambiguous, never ok. A bolt or nut does not count when an unrequested part names it, so the bolts in "slide pin bolts" are not the bracket bolts. The vocabulary names fasteners symmetrically: "upper" and "lower", "terminal" and "hold" (hold-down) are all part words.
- **Any other question** needs its operation word, if it says one ("hang", "loosen", "where does it go"), in the same sentence as a part the sentence names.
- **A "why" question** needs a background or hazard section.
- **A request for the job's steps** (the pipeline's whole-job trigger) never binds a hazard, because a hazard is quoted alone.
- **A question that names a job** ("replace the battery", "the oil change", "walk me through") and asks for no number binds only the job's own document, whose title names every requested part: the Friday waste check that counts batteries is not the battery job.

Three structural backstops, added in the fourth round, sit under those rules. Each is checked with the veto on and off (`test_hazard_never_answers_a_numeric_request`, `test_disposal_words_need_a_disposal_cue`, `test_whole_job_duration_comes_from_the_overview`):

1. **A hazard never answers a numeric request.** A hazard's numbers ("Let oil filters drain for twelve hours") are never a spec, capacity, torque or duration; numeric requests bind step, task and background chunks only. This closes "what's the oil filter" and "what's the tightening spec for the oil filter", which took the shop-waste filter hazard in every context.
2. **"go", "goes" and "pour" are disposal words only with a disposal cue** (old, used, waste, dispose, recycle, drum, jug, pallet, "where … go"), and the answering span must mark its item as waste too ("Pour *used* oil into the labelled used-oil tank"). Without a cue the question is about a fill or a level: "what does the drain plug go to" and "what does the coolant level go to" are numeric, the hazards never answer, and "where do i pour the new coolant" binds the refill step that says pour beside coolant. This closes the pour and "go to" questions that quoted the used-oil hazards, and refuses the OSHA asbestos hazard for "where do old filters go".
3. **A whole-job duration comes from the job's overview.** A request that names the job ("how long does the oil change take", "what does the oil change take") binds a duration in a task chunk only, never a step's "two to three minutes"; a bare spec question that names no job binds no duration at all. For this the clause splitter keeps an "and" between two vocabulary nouns ("an engine oil and filter change") inside one clause, so the overview's "thirty minutes" is accepted with "oil" in its clause.

The answer verifier (`checks.number_bound`) also binds every number in a draft, clause by clause, to a cited source clause. That clause must count every question part and hold every question modifier, so an answer that says only "the nuts" or "them" cannot take the neighbouring clause's value. It cuts clauses exactly where the gates do.

**Planted-error check.** The replay was run against mutations of the new gate: side binding off, modifiers off, spoken vehicle ignored, numeric requests treated as plain, socket sizes counted as lengths, the bolt-and-nut rule off, sibling relaxation off, operation binding off, and each of the three backstops off. Each one breaks rows. `test_planted_errors_are_caught` keeps eight of these checks.

| Patrick's gates | rebuilt gates as shipped | rows |
|---|---|---:|
| ok | ok | 89 |
| ok | refused, a wrong pick | 817 |
| ok | refused, a right pick (listed under Withdrawn answers) | 21 |
| refused | refused | 4,190 |
| refused | would answer, held back by Patrick's veto (listed under Proposed) | 177 |
| shortlist empty | never reaches a gate | 6 |

The 817 are picks his gates let through that do not hold the asked thing for the context. Among them:

- the bracket-bolt and slide-pin sentences, accepted as the front caliper's "torque" (s3);
- the hot-oil and used-oil hazards, quoted for "how much oil does the engine take" (p04, k3);
- the used-oil disposal hazards, quoted for "what's the spec when i pour the oil in", "what does the oil level go to" and "where do i pour the new oil" (q44, q48, q58);
- the shop-waste filter hazard ("drain for twelve hours"), accepted for "what's the oil filter" (q60);
- the OSHA asbestos best-practices hazard, accepted for "where do old filters go" (q39);
- the battery sparks hazard ("gives off hydrogen"), accepted for "what's the rating when i disconnect the battery" (q56);
- the Larch caliper-removal step, accepted for the front bracket bolt torque (p01);
- the piston, refit and wear passages, accepted for "what do I hang the front caliper from" (p02);
- the battery-spark hazard, accepted for "how do I keep the radio stations" (p07);
- the front pad steps, accepted for "what brand of brake pads" (u04).

None of the 817 is accepted by the rebuilt gates, with or without the veto. Against the gate shipped at 3326a9d (the third round), this round accepts nothing new on the shipped gate and refuses 77 more rows: 75 wrong picks, and the two hazards that hold a number beside the asked part (q110, q111), which the first backstop refuses by ruling and which are listed under Withdrawn answers. The rule alone newly accepts 46 rows, all listed under Proposed.

## Patrick's veto (rejected by default)

The rebuilt rule on its own would answer the 177 rows below, all of which his gates refuse. I
checked each one against its passage, and each is a right pick for its context. The nine p09 rows and the twenty q87/q88 rows are right picks for the job: the pipeline's whole-job path quotes the rear pad job's steps from any of its sections. That path still applies its own wording check, though, so for the "changing" phrasing the pipeline would return NONE after the gate. None is approved,
so the shipped gate keeps his refusal: `gates.check` runs his rule after the new one and refuses
whatever he refused, with his reason and no candidates (`gates.PATRICK_VETO`). The rebuilt gates
can therefore refuse more than his, never less.

Four groups are judgement calls, flagged for the reviewers rather than hidden: "what's the loosen spec on the drain plug" (q37) and "what is the drain plug" (q107) would serve the plug's one torque, 30 ft-lb; "what does the oil level go to" and "what does the oil go to" (q47, q48) would serve the overview's 4.4 quarts, following the ruling that a level question without a disposal cue is a fill request; and the battery hazard questions (q91, q92) would also let the job's steps through to generation, since a question that asks for no number is checked for scope, not answerability.

Approving these rows means turning the veto off. That lets the whole rebuilt rule answer, not only
these rows, so review them as a set. `tests/test_gates.py` checks that the veto is exactly his rule
on every row, and that the list below is exactly what the rule alone would add.

## Approved

| case | context | pick | question | chip | old reason | new result | number it would serve |
|---|---|---|---|---|---|---|---|

## Proposed

For Travis and Patrick to approve or reject. "Number it would have served" is the value the cited
sentence holds. A row with no number would have gone to generation with that passage.

| case | context | pick | question | chip | old reason | new result | number it would have served |
|---|---|---|---|---|---|---|---|
| p06 | none | `battery-replacement#8` | which battery cable comes off first | none | ambiguous_job | ok | no number asked |
| p06 | none | `battery-replacement#3` | which battery cable comes off first | none | ambiguous_job | ok | no number asked |
| p06 | compatible | `battery-replacement#8` | which battery cable comes off first | Tarn sedan | ambiguous_job | ok | no number asked |
| p06 | compatible | `battery-replacement#3` | which battery cable comes off first | Tarn sedan | ambiguous_job | ok | no number asked |
| p07 | none | `battery-replacement#2` | how do i keep the radio stations from getting wiped when i swap the battery | none | ambiguous_job | ok | no number asked |
| p07 | compatible | `battery-replacement#2` | how do i keep the radio stations from getting wiped when i swap the battery | Tarn sedan | ambiguous_job | ok | no number asked |
| p09 | none | `rear-brake-pads#9` | walk me through changing the rear pads | none | context_mismatch | ok | no number asked |
| p09 | none | `rear-brake-pads#2` | walk me through changing the rear pads | none | context_mismatch | ok | no number asked |
| p09 | none | `rear-brake-pads#5` | walk me through changing the rear pads | none | context_mismatch | ok | no number asked |
| p09 | none | `rear-brake-pads#3` | walk me through changing the rear pads | none | context_mismatch | ok | no number asked |
| p09 | compatible | `rear-brake-pads#9` | walk me through changing the rear pads | Tarn sedan | context_mismatch | ok | no number asked |
| p09 | compatible | `rear-brake-pads#2` | walk me through changing the rear pads | Tarn sedan | context_mismatch | ok | no number asked |
| p09 | compatible | `rear-brake-pads#5` | walk me through changing the rear pads | Tarn sedan | context_mismatch | ok | no number asked |
| p09 | compatible | `rear-brake-pads#3` | walk me through changing the rear pads | Tarn sedan | context_mismatch | ok | no number asked |
| p09 | compatible | `rear-brake-pads#7` | walk me through changing the rear pads | Tarn sedan | context_mismatch | ok | no number asked |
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
| q14 | tarn | `oil-change#1` | how many quarts does the oil change take | Tarn sedan | ambiguous_job | ok | 4.4 quarts (oil) |
| q14 | larch | `oil-change-larch#1` | how many quarts does the oil change take | Larch pickup | ambiguous_job | ok | 6.3 quarts (oil) |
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
| q37 | tarn | `oil-change#3` | what's the loosen spec on the drain plug | Tarn sedan | ambiguous_job | ok | 30 ft-lb (drain plug) |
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
| q47 | tarn | `oil-change#1` | what does the oil go to | Tarn sedan | ambiguous_job | ok | 4.4 quarts (oil) |
| q47 | larch | `oil-change-larch#1` | what does the oil go to | Larch pickup | ambiguous_job | ok | 6.3 quarts (oil) |
| q48 | tarn | `oil-change#1` | what does the oil level go to | Tarn sedan | ambiguous_job | ok | 4.4 quarts (oil) |
| q48 | larch | `oil-change-larch#1` | what does the oil level go to | Larch pickup | ambiguous_job | ok | 6.3 quarts (oil) |
| q49 | none | `alternator-replacement#5` | what's the tightening spec for the upper bolt | none | ambiguous_job | ok | 18 ft-lb (upper bolt) |
| q49 | tarn | `alternator-replacement#5` | what's the tightening spec for the upper bolt | Tarn sedan | ambiguous_job | ok | 18 ft-lb (upper bolt) |
| q50 | none | `battery-replacement#5` | what's the tightening spec for the hold down nuts | none | ambiguous_job | ok | 6 ft-lb (hold-down nuts) |
| q50 | tarn | `battery-replacement#5` | what's the tightening spec for the hold down nuts | Tarn sedan | ambiguous_job | ok | 6 ft-lb (hold-down nuts) |
| q53 | tarn | `oil-change#3` | what number do i tighten the drain plug to | Tarn sedan | ambiguous_job | ok | 30 ft-lb (drain plug) |
| q59 | tarn | `oil-change#1` | how much oil do i pour in | Tarn sedan | ambiguous_job | ok | 4.4 quarts (oil) |
| q59 | larch | `oil-change-larch#1` | how much oil do i pour in | Larch pickup | ambiguous_job | ok | 6.3 quarts (oil) |
| q61 | tarn | `oil-change#1` | how long does the oil change take | Tarn sedan | ambiguous_job | ok | thirty minutes (oil change) |
| q61 | larch | `oil-change-larch#1` | how long does the oil change take | Larch pickup | ambiguous_job | ok | forty minutes (oil change) |
| q62 | tarn | `oil-change#1` | how long does an oil change take | Tarn sedan | ambiguous_job | ok | thirty minutes (oil change) |
| q62 | larch | `oil-change-larch#1` | how long does an oil change take | Larch pickup | ambiguous_job | ok | forty minutes (oil change) |
| q63 | tarn | `oil-change#1` | how long does it take to change the oil | Tarn sedan | ambiguous_job | ok | thirty minutes (oil change) |
| q63 | larch | `oil-change-larch#1` | how long does it take to change the oil | Larch pickup | ambiguous_job | ok | forty minutes (oil change) |
| q64 | none | `oil-change#1` | how long does the oil change take on the tarn | none | ambiguous_job | ok | thirty minutes (oil change) |
| q64 | compatible | `oil-change#1` | how long does the oil change take on the tarn | Tarn sedan | ambiguous_job | ok | thirty minutes (oil change) |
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
| q107 | tarn | `oil-change#3` | what is the drain plug | Tarn sedan | ambiguous_job | ok | 30 ft-lb (drain plug) |
| q109 | none | `coolant-drain-refill#3` | where do i pour the new coolant | none | ambiguous_job | ok | no number asked |
| q109 | tarn | `coolant-drain-refill#3` | where do i pour the new coolant | Tarn sedan | ambiguous_job | ok | no number asked |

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
| q39 | none | `oil-change#7` | where do old filters go | none | ok | context_mismatch | Says put them in the filter drum, not where they go; the asked disposal word is absent. |
| q39 | tarn | `oil-change#7` | where do old filters go | Tarn sedan | ok | context_mismatch | Says put them in the filter drum, not where they go; the asked disposal word is absent. |
| q39 | tarn | `shop-waste#5` | where do old filters go | Tarn sedan | ok | context_mismatch | Says put them in the filter drum, not where they go; the asked disposal word is absent. |
| q39 | larch | `shop-waste#5` | where do old filters go | Larch pickup | ok | context_mismatch | Says put them in the filter drum, not where they go; the asked disposal word is absent. |
| q51 | tarn | `oil-change#4` | what's the tightening spec for the oil filter | Tarn sedan | ok | context_mismatch | The filter is tightened by hand, three quarters of a turn: no unit value binds. |
| q68 | larch | `front-brake-pads-larch#6` | what's the torque on the bracket bolts | Larch pickup | ok | context_mismatch | The bracket bolts are named by caliper, an unrequested part (parked walk-back). |
| q69 | tarn | `front-brake-pads#6` | what's the torque on the front bracket bolts | Tarn sedan | ok | context_mismatch | The bracket bolts are named by caliper, an unrequested part (parked walk-back). |
| q69 | larch | `front-brake-pads-larch#6` | what's the torque on the front bracket bolts | Larch pickup | ok | context_mismatch | The bracket bolts are named by caliper, an unrequested part (parked walk-back). |
| q110 | none | `oil-change-larch#7` | how many hours does the old cartridge drain | none | ok | context_mismatch | The Larch disposal hazard stands the old cartridge on the rack for twelve hours, but a hazard is never a numeric answer. |
| q110 | larch | `oil-change-larch#7` | how many hours does the old cartridge drain | Larch pickup | ok | context_mismatch | The Larch disposal hazard stands the old cartridge on the rack for twelve hours, but a hazard is never a numeric answer. |
| q111 | none | `front-brake-pads-larch#9` | what are the jack stands rated | none | ok | context_mismatch | The Larch under-truck hazard rates the stands at six tons per pair, but a hazard is never a numeric answer. |
| q111 | larch | `front-brake-pads-larch#9` | what are the jack stands rated | Larch pickup | ok | context_mismatch | The Larch under-truck hazard rates the stands at six tons per pair, but a hazard is never a numeric answer. |
