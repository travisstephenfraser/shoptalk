# Gate flips: rebuilt context gates against Patrick's

2026-11-09, Task 4 of the ShopTalk web-app plan, revised after three rounds of review the same day. This file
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

`tests/test_gates.py` replays `tests/fixtures/gate_cases.jsonl`, which has 1,539 rows:

- the 25 first_signal cases: their gold ids, the empty-gold rows, and every top-12 pick of each context, including same-document distractors;
- the 7 confusers that `evals/confusers.py` generates;
- 3 cases with a vehicle said aloud;
- 3 cases written to catch planted errors: sentence-level side, a socket size read as a length, and a caliper credited with its bracket bolts' torque;
- 8 cases from review: a bare "bolts" or "nuts" (f1, f2), one sentence holding two fastener values (f3 upper bolt, f4 hold-down nuts, f5 terminal nuts), a unit after "how many" (a1), and "take … off" as an operation (b1, b2).

Each case runs with no chip, a compatible chip and a conflicting one. Patrick's gates take no chip, so for them the chip is said aloud ("... on the tarn sedan"). The expectations were written by hand from the corpus text, per case. The `mechanic` field says whether a careful mechanic would accept the pick, and the `note` fields mark where the mechanic would answer but the gate refuses.

What a pick must show depends on the question:

- **A question that asks for a number** needs a value of the asked kind in a clause that names every requested part and modifier. When in doubt a question that names no quantity and no operation is treated as numeric: "spec", "set to", "take" (unless "take off/out"), "be at" and "what are the <part>" all count. A unit after "how many" ("foot pounds", "quarts") names the kind; it is not a count. A number for a bare "bolts" or "nuts" is refused, since the question does not say which, and a picked chunk that gives the asked fastener two values the question does not choose between is ambiguous, never ok. A bolt or nut does not count when an unrequested part names it, so the bolts in "slide pin bolts" are not the bracket bolts. The vocabulary names fasteners symmetrically: "upper" and "lower", "terminal" and "hold" (hold-down) are all part words.
- **Any other question** needs its operation word, if it says one ("hang", "loosen", "where does it go"), in the same sentence as a part the sentence names.
- **A "why" question** needs a background or hazard section.
- **A request for the job's steps** (the pipeline's whole-job trigger) never binds a hazard, because a hazard is quoted alone.

The answer verifier (`checks.number_bound`) also binds every number in a draft, clause by clause, to a cited source clause. That clause must count every question part and hold every question modifier, so an answer that says only "the nuts" or "them" cannot take the neighbouring clause's value.

**Planted-error check.** The replay was run against mutations of the new gate: side binding off, modifiers off, spoken vehicle ignored, numeric requests treated as plain, socket sizes counted as lengths, the bolt-and-nut rule off, sibling relaxation off, and, since review, operation binding off. Each one breaks rows. The first run caught only four of the seven, and the side, size and caliper cases were added for that. `test_planted_errors_are_caught` keeps five of these checks.

| Patrick's gates | rebuilt gates as shipped | rows |
|---|---|---:|
| ok | ok | 47 |
| ok | refused, a wrong pick | 216 |
| ok | refused, a right pick (listed under Withdrawn answers) | 7 |
| refused | refused | 1,225 |
| refused | would answer, held back by Patrick's veto (listed under Proposed) | 38 |
| shortlist empty | never reaches a gate | 6 |

The 216 are picks his gates let through that do not hold the asked thing for the context. Among them:

- the bracket-bolt and slide-pin sentences, accepted as the front caliper's "torque" (s3);
- the hot-oil and used-oil hazards, quoted for "how much oil does the engine take" (p04, k3);
- the Larch caliper-removal step, accepted for the front bracket bolt torque (p01);
- the piston, refit and wear passages, accepted for "what do I hang the front caliper from" (p02);
- the battery-spark hazard, accepted for "how do I keep the radio stations" (p07);
- the front pad steps, accepted for "what brand of brake pads" (u04).

None of the 216 is accepted by the rebuilt gates, with or without the veto.

## Patrick's veto (rejected by default)

The rebuilt rule on its own would answer the 38 rows below, all of which his gates refuse. I
checked each one against its passage, and each is a right pick for its context. The nine p09 rows are right picks for the job: the pipeline's whole-job path quotes the rear pad job's steps from any of its sections. That path still applies its own wording check, though, so for this exact phrasing ("changing") the pipeline would return NONE after the gate. None is approved,
so the shipped gate keeps his refusal: `gates.check` runs his rule after the new one and refuses
whatever he refused, with his reason and no candidates (`gates.PATRICK_VETO`). The rebuilt gates
can therefore refuse more than his, never less.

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
