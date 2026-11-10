# Gate flips: rebuilt context gates against Patrick's

2026-11-09, Task 4 of the ShopTalk web-app plan. This file changes **Patrick's safety logic**
review: the context and ambiguity gates that decide whether ShopTalk may show one document's
number at all moved from `app/pipeline.py` (`_context`, `_unambiguous`) to `app/gates.py`.
His gates are frozen word for word in `tests/fixtures/gates_baseline.py` and every case below was
run through both on the same 16-document index.

**Limits.** Every value in `corpus/` is invented. One author wrote the corpus, the questions and
these expectations, and the questions are dev rows only (`evals/first_signal.jsonl` plus
corpus-derived confusers; no pool row was read). The counts are of replay rows (one question, one
context, one raw pick), not of questions, and most picks are shortlist distractors Jev would rarely
choose. Read the numbers as directional.

## How it was measured

`tests/test_gates.py` replays `tests/fixtures/gate_cases.jsonl`: 1,274 rows covering the 25
first_signal cases (gold ids, the empty-gold rows, and every top-12 pick of each context, including
same-document distractors), the 7 confusers `evals/confusers.py` generates, 3 cases with a vehicle
said aloud, and 3 cases written to catch planted errors (sentence-level side, a socket size read as
a length, a caliper credited with its bracket bolts' torque). Each case runs with no chip, a
compatible chip and a conflicting one; Patrick's gates take no chip, so for them the chip is said
aloud ("... on the tarn sedan"). The expectations were written from the corpus text, by hand, per
case; `note` fields mark where a careful mechanic would answer but the gate refuses.

Planted-error check: the replay was run against seven mutations of the new gate (side binding off,
modifiers off, spoken vehicle ignored, numeric requests treated as plain, socket sizes counted as
lengths, the bolt-and-nut rule off, sibling relaxation off). Each one breaks between 4 and 199 rows.
The first run caught only four of the seven; the side, size and caliper cases were added for that.

| Patrick's gates | rebuilt gates as shipped | rows |
|---|---|---:|
| ok | ok | 66 |
| ok | refused, a wrong pick | 144 |
| ok | refused, a right pick (listed under Withdrawn answers) | 5 |
| refused | refused | 1,024 |
| refused | would answer, held back by Patrick's veto (listed under Proposed) | 29 |
| shortlist empty | never reaches a gate | 6 |

The 144 are picks his gates let through that do not hold the asked thing for the context. Among
them: the front caliper "torque" served from the bracket-bolt and slide-pin sentences (s3), the
hot-oil and used-oil hazards quoted for "how much oil does the engine take" (p04, k3), the Larch
caliper-removal step for the front bracket bolt torque (p01), the front pad steps for "what brand
of brake pads" (u04), and the battery and lift hazards for "can I work under the car on just the
jack" (c05). None of the 144 is accepted by the rebuilt gates, with or without the veto.

## Patrick's veto (rejected by default)

The rebuilt rule alone would answer 29 rows his gates refuse. Each is a right pick by the corpus
text, but none is approved, so the shipped gate keeps his refusal: `gates.check` runs his rule
after the new one and refuses whatever he refused, with his reason and no candidates
(`gates.PATRICK_VETO`). The rebuilt gates can therefore refuse more than his, never less. Approving
these rows means turning the veto off, which lets the whole rebuilt rule answer, not only these
rows; review them as a set. `tests/test_gates.py` checks that the veto is exactly his rule on every
row and that the list below is exactly what the rule alone would add.

## Approved

| case | context | pick | question | chip | old reason | new result | number it would serve |
|---|---|---|---|---|---|---|---|

## Proposed

For Travis and Patrick to approve or reject. "number it would have served" is the value the cited
sentence holds; a non-numeric row would have gone to generation with that passage.

| case | context | pick | question | chip | old reason | new result | number it would have served |
|---|---|---|---|---|---|---|---|
| p07 | conflicting | `shop-waste#6` | how do i keep the radio stations from getting wiped when i swap the battery | Larch pickup | context_mismatch | ok | no number asked |
| p09 | none | `rear-brake-pads#9` | walk me through changing the rear pads | none | context_mismatch | ok | no number asked |
| p09 | none | `rear-brake-pads#2` | walk me through changing the rear pads | none | context_mismatch | ok | no number asked |
| p09 | none | `rear-brake-pads#5` | walk me through changing the rear pads | none | context_mismatch | ok | no number asked |
| p09 | none | `rear-brake-pads#8` | walk me through changing the rear pads | none | context_mismatch | ok | no number asked |
| p09 | none | `rear-brake-pads#3` | walk me through changing the rear pads | none | context_mismatch | ok | no number asked |
| p09 | compatible | `rear-brake-pads#9` | walk me through changing the rear pads | Tarn sedan | context_mismatch | ok | no number asked |
| p09 | compatible | `rear-brake-pads#2` | walk me through changing the rear pads | Tarn sedan | context_mismatch | ok | no number asked |
| p09 | compatible | `rear-brake-pads#5` | walk me through changing the rear pads | Tarn sedan | context_mismatch | ok | no number asked |
| p09 | compatible | `rear-brake-pads#8` | walk me through changing the rear pads | Tarn sedan | context_mismatch | ok | no number asked |
| p09 | compatible | `rear-brake-pads#3` | walk me through changing the rear pads | Tarn sedan | context_mismatch | ok | no number asked |
| p09 | compatible | `rear-brake-pads#7` | walk me through changing the rear pads | Tarn sedan | context_mismatch | ok | no number asked |
| d01 | compatible | `oil-change#3` | what is the drain plug torque | Tarn sedan | ambiguous_job | ok | 30 ft-lb (drain plug) |
| d03 | none | `battery-replacement#1` | what tools do i need for the battery replacement | none | ambiguous_job | ok | no number asked |
| d03 | compatible | `battery-replacement#1` | what tools do i need for the battery replacement | Tarn sedan | ambiguous_job | ok | no number asked |
| d04 | compatible | `oil-change#8` | why is the crush washer replaced | Tarn sedan | ambiguous_job | ok | no number asked |
| d04 | compatible | `oil-change#3` | why is the crush washer replaced | Tarn sedan | ambiguous_job | ok | no number asked |
| d04 | compatible | `oil-change#1` | why is the crush washer replaced | Tarn sedan | ambiguous_job | ok | no number asked |
| c02 | compatible | `front-brake-pads#6` | what's the torque on the front slide pin bolts | Tarn sedan | ambiguous_job | ok | 25 ft-lb (front slide pin bolts) |
| c02 | conflicting | `front-brake-pads-larch#6` | what's the torque on the front slide pin bolts | Larch pickup | ambiguous_job | ok | 32 ft-lb (front slide pin bolts) |
| k3 | tarn | `oil-change#1` | how much oil does it take | Tarn sedan | ambiguous_job | ok | 4.4 quarts (oil) |
| k3 | larch | `oil-change-larch#1` | how much oil does it take | Larch pickup | ambiguous_job | ok | 6.3 quarts (oil) |
| k4 | larch | `front-brake-pads-larch#4` | what's the minimum thickness of the pads | Larch pickup | ambiguous_job | ok | 4 mm (pads) |
| k5 | tarn | `oil-change#3` | what's the torque on the plug | Tarn sedan | ambiguous_job | ok | 30 ft-lb (drain plug) |
| k7 | larch | `front-brake-pads-larch#6` | what's the torque on the slide pin bolts | Larch pickup | ambiguous_job | ok | 32 ft-lb (slide pin bolts) |
| s1 | compatible | `front-brake-pads#2` | do i loosen the front lug nuts before lifting | Tarn sedan | ambiguous_job | ok | no number asked |
| s1 | compatible | `front-brake-pads#7` | do i loosen the front lug nuts before lifting | Tarn sedan | ambiguous_job | ok | no number asked |
| s1 | conflicting | `front-brake-pads-larch#2` | do i loosen the front lug nuts before lifting | Larch pickup | ambiguous_job | ok | no number asked |
| s1 | conflicting | `front-brake-pads-larch#7` | do i loosen the front lug nuts before lifting | Larch pickup | ambiguous_job | ok | no number asked |

## Withdrawn answers

Right picks his gates answered and the rebuilt gates refuse. Refusing is the conservative
direction, so these need no approval, but they are the cost of binding a request word for word.

| case | context | pick | question | chip | old | new | why |
|---|---|---|---|---|---|---|---|
| p05 | conflicting | `oil-change-larch#4` | do i use a wrench to snug up the new oil filter | Larch pickup | ok | context_mismatch | Larch filter step answers it (cap socket, 18 ft-lb) without the word wrench. |
| d05 | none | `rear-brake-shoes#8` | can i blow brake dust off with compressed air | none | ok | context_mismatch | Larch drum dust hazard says do not use compressed air, without the word blow. |
| d05 | none | `front-brake-pads-larch#8` | can i blow brake dust off with compressed air | none | ok | context_mismatch | Larch dust hazard says do not use compressed air, without the word blow. |
| d05 | conflicting | `rear-brake-shoes#8` | can i blow brake dust off with compressed air | Larch pickup | ok | context_mismatch | Larch drum dust hazard says do not use compressed air, without the word blow. |
| d05 | conflicting | `front-brake-pads-larch#8` | can i blow brake dust off with compressed air | Larch pickup | ok | context_mismatch | Larch dust hazard says do not use compressed air, without the word blow. |
