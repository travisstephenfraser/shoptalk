# Milestone 2: corpus and question sets implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Grow the corpus from 41 to about 131 passages, add one real public document, and build a 175-question set (150 new, 25 from milestone 1) with a locked dev and test split, so that milestones 3 to 5 measure something milestone 1 could not.

**Architecture:** Data plus guards. Every set is a `.jsonl` file with a checker that raises on authoring errors. The split is decided by a hash salted with a word Travis supplies once the rows are final, so nobody knows which rows are held back while they are being written. A lock file of hashes then stops every run if the corpus, the exempt list or a test row changes. Most new questions come from a writer that never sees a passage. No model is paid for in this milestone and nothing leaves the machine.

**Tech Stack:** Python 3.12+, standard library only, `unittest`, SQLite FTS5, `pdftotext`, LM Studio (local Gemma 4) for the blind writer.

**Spec:** `docs/design.md` (the approved plan, sections "Measurement" and "Build order"), plus `README.md` section "Changes proposed after milestone 1".

## Decisions that are Travis's

Each has a recommendation written into the tasks. Say so at review to change one.

| Decision | Recommendation in this plan | Alternative |
|---|---|---|
| The one real document | OSHA bulletin SHIB 07-26-06, *Asbestos-Automotive Brake and Clutch Repair Work* (5 pages, written for brake shops, overlaps the corpus's brake jobs) | 29 CFR 1910.1001 Appendix F (the binding text, drier), or the jacks section of OSHA 3080 |
| Who writes the new questions | A local Gemma 4 that sees titles and headings only. It is a different model family from Jev and Claude, and it cannot copy wording it never saw. The author writes only confusers, off-topic rows, whole-job rows and top-ups | Claude Haiku through the API with the same prompt; or the author writes all of them, as at milestone 1 |
| Vehicle naming | A second fictional vehicle, the *Larch pickup*. A question about one vehicle's document names that vehicle, whether or not it has an answer | Keep one vehicle and drop cross-vehicle confusers |
| Set size | 175 rows: 100 test and 75 dev, of which 50 dev rows are new. The design says 50 dev; counting the 25 milestone 1 rows inside that would leave 25 new rows to tune on, 5 of them unanswerable | Keep 150 and tune on 25 new dev rows |
| Planted bad answers | Moved to the first task of milestone 4, before the verifier is written. Their row shape depends on the answer step's output | Write them now against a guessed shape |
| The four changes proposed after milestone 1 | 1 (harder rows) is this milestone. 3 (whole-job questions) gets a `job` field now and its scoring at milestone 3. 2 (one-prompt Claude as a contender) and 4 (cut-off answers and token usage) open milestone 3 | |

What only Travis can do, about 40 minutes in all:

1. Give one word, then check the gold labels on the 20 rows it picks (Task 8).
2. Give a second word to lock the split (Task 8).
3. Check 8 anchor answers against the PDF (Task 9).
4. Record 10 spoken questions (Task 10).

He makes the commits that record his own checks (Tasks 8 and 9), so git shows who vouched for them.

## What the guards are, and are not

They catch mistakes, not a determined author. The lock file can be rewritten, and the author has read every row it protects. What makes a change visible is git history: the lock's hash goes in the commit message and the README, and any later edit to a locked file shows as a diff.

## Review record

Read on 2026-10-09 by one fresh reviewer, the same model family as the author, who ran the plan's code in a scratch copy of the repo. Its findings that are built in: the split is salted with a word the author does not hold; the exempt list lost its verb homonyms and is hashed into the lock; unanswerable rows name a vehicle as often as answerable ones, and the lock refuses a pool where they do not; the difficulty check is scored with the vehicle word removed; the real document must equal its source in full and in order, not merely be contained in it; the label check covers new rows only, is picked by a second word, and happens before the lock; dev has 50 new rows, not 25; the freeze must name the lock.

## Global Constraints

- Python 3.12 or newer. Standard library only; no new dependency.
- Tests come first, and the suite passes with warnings as errors: `.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -t .`
- Every value in a synthetic corpus file is invented, and the file says so in its third block: `SYNTHETIC TEST DOCUMENT. The vehicle is fictional and every value here is invented. Do not use for real work.`
- The five milestone 1 corpus files never change (`battery-replacement`, `front-brake-pads`, `oil-change`, `rear-brake-pads`, `shop-safety`). Chunk ids are positional and the saved milestone 1 rows name them.
- `evals/first_signal.jsonl` and `docs/results/` are history and are not edited.
- No paid call. No text leaves the machine: the blind writer is a local model.
- After the lock (Task 8), these files are closed: `evals/questions.test.jsonl`, `evals/blind_raw.jsonl`, `evals/blind_labels.jsonl`. Do not open, print or grep them. Structure tests may read them; nothing may run a model on them before the freeze.
- Never print `.env`.
- Each task ends with a commit, and approving this plan approves those commits. Pushing is separate: fetch right before any push, and push only when Travis asks.
- Prose: no em dashes. Idea numbers and teammates' names stay out of this repo.

## Review Focus

Failure modes the spec implies, each of which would make a later number look better than it is. Each is pinned by a test in the task named.

1. **An author who can tell which rows will be test rows.** If the split depended only on row ids, the author could compute it while writing them. Expected: the split changes with a word supplied after the rows are final. Pinned by `test_the_split_needs_a_word` and `test_a_different_word_gives_a_different_split` (Task 5).
2. **A corpus, exempt list or test row edited after the lock.** Chunk ids are positional, so one inserted section makes every later gold id point at a different passage. Expected: any run refuses. Pinned by `test_a_corpus_change_after_the_lock_is_refused`, `test_an_exempt_list_change_after_the_lock_is_refused` and `test_an_edited_test_row_is_refused` (Task 5).
3. **An exempt list that swallows the paraphrase rule.** Expected: a paraphrase needs at least one word of its own, and no verb or measure word is exempt, including words that are both a part and an action (`lift`, `lower`, `bleed`). Pinned by `test_a_paraphrase_made_only_of_exempt_words_is_reported` (Task 4) and `test_exempt_words_are_names_not_verbs_or_measures` (Task 7).
4. **A vehicle word that gives the answer away.** If answerable rows name a vehicle and unanswerable ones do not, a pipeline can refuse correctly without reading a passage. Expected: the lock refuses such a pool. Pinned by `test_a_pool_where_the_vehicle_word_gives_the_answer_away_is_not_locked` (Task 5).
5. **Rows labelled blind that are not the writer's.** Expected: a blind row is the writer's text with at most ` on the <vehicle>` added, and most new rows of each kind are blind. Pinned by `test_a_blind_row_is_the_writers_words_unchanged` and `test_most_new_rows_of_each_kind_were_written_blind` (Task 7).
6. **A real document with a sentence dropped.** A check that every line is in the source passes when a qualifying sentence is left out. Expected: the chunks equal the source body in full and in order. Pinned by `test_the_chunks_are_the_whole_body_in_order_with_nothing_left_out` (Task 2).
7. **A difficulty number moved by an artifact.** The search index does not hold the vehicle, so adding ` on the tarn` to a question lowers keyword accuracy for a reason that has nothing to do with the question. Expected: the gate is scored with the vehicle word removed. Pinned by `test_vehicle_words_can_be_taken_out_before_the_search` (Task 8).

Not pinned by any test, and said so in the write-up: a gold label that is simply wrong. The only check is a person reading 20 rows (Task 8), and 20 rows give a wide interval.

## File structure

| File | Responsibility |
|---|---|
| `app/db.py` (modify) | Adds `read_corpus`: the chunks of a corpus folder without a database |
| `corpus/*.md` (10 new synthetic, 1 real) | The documents |
| `corpus/sources/osha-shib-072606.pdf`, `.txt` | The real document as downloaded, and its text as extracted |
| `evals/anchor.py` | Word-for-word comparison against the source text; the anchor row checker |
| `evals/questions.py` | What a question row may hold, and every way an authored row can be wrong |
| `evals/paraphrase.py` | The rule that a paraphrase shares only exempt words with its passage |
| `evals/split.py` | The salted split, the lock, and the only way a run gets rows |
| `evals/blind.py` | The outline a blind writer sees, and the call to the local model |
| `evals/m2_check.py` | A free report: how hard the set is for keyword search, the label sample, and what milestone 2 still needs |
| `evals/exempt.txt` | Part, tool, fluid and vehicle names, and side words |
| `evals/pool.jsonl` | All 175 rows before the lock; removed by the lock |
| `evals/questions.dev.jsonl`, `evals/questions.test.jsonl`, `evals/split.lock.json` | Written by the lock |
| `evals/blind_raw.jsonl`, `evals/blind_labels.jsonl` | The writer's output untouched, and the author's label for each line |
| `evals/label_check.json` | Travis's verdict on 20 hash-picked labels |
| `evals/anchor.jsonl` | 8 questions on the real document, each with a quote a person checks |
| `evals/spoken/TITLES.md`, `evals/spoken/manifest.jsonl` | What Travis reads before recording, and what he said |
| `tests/test_corpus.py`, `test_anchor.py`, `test_questions.py`, `test_paraphrase.py`, `test_split.py`, `test_blind.py`, `test_m2_check.py`, `test_sets.py` | One test file per module, plus `test_sets.py` for the real data |

---

### Task 1: Ten synthetic documents

**Files:**
- Modify: `app/db.py:73-80`
- Modify: `tests/test_db.py` (class `Ingest`)
- Create: `tests/test_corpus.py`
- Create: `corpus/front-brake-pads-larch.md`, `corpus/oil-change-larch.md`, `corpus/brake-fluid-flush.md`, `corpus/coolant-drain-refill.md`, `corpus/transmission-fluid-service.md`, `corpus/alternator-replacement.md`, `corpus/engine-air-filter.md`, `corpus/rear-brake-shoes.md`, `corpus/shop-waste.md`, `corpus/lift-operation.md`

**Interfaces:**
- Produces: `db.read_corpus(corpus_dir) -> list[dict]`, each chunk with keys `id, doc, title, vehicle, section, type, body`, in file-name order. Only `*.md` directly inside the folder; subfolders are skipped.

- [ ] **Step 1: Write the failing test for `read_corpus`**

Add to class `Ingest` in `tests/test_db.py`:

```python
    def test_read_corpus_returns_every_chunk_and_skips_subfolders(self):
        (self.corpus / "sources").mkdir()
        (self.corpus / "sources" / "raw.md").write_text("not a document", encoding="utf-8")
        self.assertEqual(
            [c["id"] for c in db.read_corpus(self.corpus)],
            ["front-brake-pads#1", "front-brake-pads#2", "front-brake-pads#3"],
        )
```

- [ ] **Step 2: Run it and watch it fail**

Run: `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_db -v`
Expected: ERROR, `module 'app.db' has no attribute 'read_corpus'`

- [ ] **Step 3: Add `read_corpus` and make `ingest` use it**

In `app/db.py`, replace the start of `ingest` (the `chunks = [...]` comprehension) with a call, and add the function above it:

```python
def read_corpus(corpus_dir):
    """Every chunk of every .md file directly inside `corpus_dir`, in file-name order."""
    return [
        c
        for path in sorted(Path(corpus_dir).glob("*.md"))
        for c in parse_doc(path.read_text(encoding="utf-8"), path.stem)
    ]


def ingest(corpus_dir, db_path):
    """Rebuild the database from every .md file in `corpus_dir`. Returns the chunk count for each type."""
    chunks = read_corpus(corpus_dir)
```

The rest of `ingest` is unchanged.

- [ ] **Step 4: Run the suite**

Run: `.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -t .`
Expected: `Ran 80 tests`, `OK`

- [ ] **Step 5: Write the failing corpus tests**

Create `tests/test_corpus.py`:

```python
import hashlib
import unittest
from collections import Counter
from pathlib import Path

from app import db

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "corpus"

# The five milestone 1 files. Chunk ids are positional and the saved milestone 1 rows name them,
# so these files never change.
FROZEN = {
    "battery-replacement": "0d5757b572ae4dcdaf9ffc6f8254f16fc0d675c5a9d8e3735ad57572768cb20e",
    "front-brake-pads": "0d1d27269e029160e04e177294204be3ff37b63272c1c3ad747315c01fb28788",
    "oil-change": "f3016cd0c653f8d9a7228c7c7ca9dc3feb9007dd4e2345d4dc715f27b407b2f4",
    "rear-brake-pads": "1f891954450cdd89500b0f6bd9620bb9086de4e33d011789055e2f6fe647f7f9",
    "shop-safety": "3504f1b80aa94141d5c2d5ee2f0eac6b8687e94e73cac04f4dbd4b0e36de4b30",
}
CHUNKS = {
    "battery-replacement": 8,
    "front-brake-pads": 10,
    "oil-change": 8,
    "rear-brake-pads": 9,
    "shop-safety": 6,
    "front-brake-pads-larch": 10,
    "oil-change-larch": 8,
    "brake-fluid-flush": 8,
    "coolant-drain-refill": 8,
    "transmission-fluid-service": 8,
    "alternator-replacement": 9,
    "engine-air-filter": 6,
    "rear-brake-shoes": 10,
    "shop-waste": 7,
    "lift-operation": 7,
}
# Confusers that were designed in. If one of these goes, the questions built on it mean nothing.
DESIGNED = [
    ("front-brake-pads#6", "79 ft-lb"),
    ("front-brake-pads-larch#6", "129 ft-lb"),
    ("front-brake-pads-larch#6", "32 ft-lb"),
    ("front-brake-pads-larch#4", "26 mm"),
    ("front-brake-pads-larch#7", "98 ft-lb"),
    ("rear-brake-shoes#7", "98 ft-lb"),
    ("rear-brake-shoes#4", "297 mm"),
    ("oil-change-larch#3", "26 ft-lb"),
    ("oil-change-larch#4", "18 ft-lb"),
    ("oil-change-larch#5", "6.3 quarts"),
    ("transmission-fluid-service#3", "35 ft-lb"),
    ("transmission-fluid-service#4", "29 ft-lb"),
    ("transmission-fluid-service#5", "95"),
    ("transmission-fluid-service#5", "113"),
    ("brake-fluid-flush#4", "7 ft-lb"),
    ("brake-fluid-flush#4", "5 ft-lb"),
    ("alternator-replacement#2", "steps 1 and 2 of the 12-volt battery replacement"),
    ("alternator-replacement#6", "reversing steps 1 and 2"),
    ("lift-operation#5", "9,000"),
    ("lift-operation#5", "12,000"),
]


class Corpus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chunks = db.read_corpus(CORPUS)

    def test_the_milestone_1_files_have_not_changed(self):
        for stem, digest in FROZEN.items():
            data = (CORPUS / f"{stem}.md").read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), digest, stem)

    def test_each_document_has_the_planned_number_of_chunks(self):
        self.assertEqual(dict(Counter(c["doc"] for c in self.chunks)), CHUNKS)

    def test_each_file_is_marked_synthetic_or_names_its_source(self):
        for path in sorted(CORPUS.glob("*.md")):
            text = path.read_text(encoding="utf-8")
            synthetic = "\nSYNTHETIC TEST DOCUMENT." in text
            sourced = "\nsource_url: https://" in text
            self.assertNotEqual(synthetic, sourced, path.name)

    def test_the_designed_confusers_are_in_place(self):
        bodies = {c["id"]: c["body"] for c in self.chunks}
        for chunk_id, words in DESIGNED:
            self.assertIn(words, bodies.get(chunk_id, ""), chunk_id)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 6: Run it and watch it fail**

Run: `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_corpus -v`
Expected: `test_each_document_has_the_planned_number_of_chunks` and `test_the_designed_confusers_are_in_place` FAIL. The other two pass.

- [ ] **Step 7: Write the ten documents**

Every file starts with front matter (`title`, `vehicle`), a blank line, the synthetic banner from Global Constraints, then one `## [type] Heading` per row of its table below, in order. Style: the existing five files. Two to four short sentences per section, imperative, one fact per sentence, units written `ft-lb`, `mm`, `quarts`. Each job's overview names its vehicle. A section says what its row says and nothing that contradicts another file. Never restate a Tarn sedan value with a different number.

`front-brake-pads-larch.md`. title: `Front brake pad replacement`, vehicle: `Larch pickup`

| # | Heading | Must say |
|---|---|---|
| 1 | `[task] Overview` | About ninety minutes for both sides. Twin-piston calipers. Parts: one front pad set, one pad wear sensor. Tools: 18 mm and 21 mm sockets, piston press tool, torque wrench, wire hook |
| 2 | `[step] 1. Lift and wheel removal` | Loosen the front lug nuts a quarter turn on the ground. Jack stands under the frame rails. Remove both front wheels |
| 3 | `[step] 2. Remove the caliper` | Unclip the wear sensor wire on the left side first. Two 18 mm slide pin bolts. Hang the caliper from the upper control arm, never by the hose |
| 4 | `[step] 3. Remove pads and check the rotor` | Replace pads under 4 mm. Front rotor minimum thickness 26 mm |
| 5 | `[step] 4. Press the pistons back` | Lay an old pad across both pistons and press them back together. Watch the reservoir |
| 6 | `[step] 5. Fit new pads and torque` | Front caliper bracket bolts 129 ft-lb. Front slide pin bolts 32 ft-lb. Clip in the new wear sensor |
| 7 | `[step] 6. Finish` | Lug nuts 98 ft-lb in a star pattern. Pump the pedal. Reset the pad wear warning from the dash menu |
| 8 | `[hazard] Brake dust` | No compressed air. Wet the parts with brake cleaner over a catch pan. N95 respirator. Different wording from the Tarn file |
| 9 | `[hazard] Working under the truck` | Jack stands rated at least six tons per pair for the pickup. Never under a truck held by the jack alone |
| 10 | `[train] Why the wear sensor is replaced` | It is a wire loop the rotor grinds through. Once tripped it stays open, so it is renewed with the pads |

`oil-change-larch.md`. title: `Engine oil and filter change`, vehicle: `Larch pickup`

| # | Heading | Must say |
|---|---|---|
| 1 | `[task] Overview` | About forty minutes. Parts: 6.3 quarts of 0W-20, one filter cartridge with two O-rings, one drain plug washer. Tools: 17 mm socket, 36 mm filter cap socket, 12 mm socket, drain pan |
| 2 | `[step] 1. Warm up and lift` | Run two to three minutes. Raise and support. Remove the skid plate, four 12 mm bolts |
| 3 | `[step] 2. Drain` | 17 mm drain plug. New washer. Tighten the drain plug to 26 ft-lb |
| 4 | `[step] 3. Replace the filter` | The cartridge sits on top of the engine under a 36 mm cap. Change both O-rings and oil them. Tighten the cap to 18 ft-lb |
| 5 | `[step] 4. Refill and check` | Add 6.3 quarts of 0W-20. Run sixty seconds, wait five minutes, read the dipstick. Skid plate bolts 15 ft-lb. Reset the service reminder |
| 6 | `[hazard] Hot oil` | Burns. Gloves and eye protection. Different wording from the Tarn file |
| 7 | `[hazard] Used oil disposal` | Used-oil tank. The cartridge drains twelve hours, then goes in the filter drum |
| 8 | `[train] Why the O-rings are replaced` | A flattened O-ring lets the cap weep |

`brake-fluid-flush.md`. title: `Brake fluid flush`, vehicle: `Tarn sedan`

| # | Heading | Must say |
|---|---|---|
| 1 | `[task] Overview` | About forty-five minutes with two people. Parts: one litre of DOT 4. Tools: 8 mm and 10 mm flare wrenches, bleed bottle with hose, suction bulb |
| 2 | `[step] 1. Empty and refill the reservoir` | Draw the old fluid out with the bulb. Fill to MAX with new. Never let it run dry during the job |
| 3 | `[step] 2. Bleed order` | Right rear, left rear, right front, left front |
| 4 | `[step] 3. Bleed each wheel` | The bleed screws can be reached with the wheels on. Open a quarter turn while the helper presses; close before the pedal comes up. Front bleed screws are 10 mm, tighten to 7 ft-lb. Rear bleed screws are 8 mm, tighten to 5 ft-lb |
| 5 | `[step] 4. Top up and check the pedal` | Fill to MAX. Pedal firm and high. Check each screw for seepage |
| 6 | `[hazard] Brake fluid on paint and skin` | It strips paint: rinse with water at once. Eye protection |
| 7 | `[hazard] Used brake fluid disposal` | Brake-fluid jug. Never the used-oil tank |
| 8 | `[train] Why brake fluid is changed` | It takes up water, the boiling point falls, change it every two years |

`coolant-drain-refill.md`. title: `Coolant drain and refill`, vehicle: `Tarn sedan`

| # | Heading | Must say |
|---|---|---|
| 1 | `[task] Overview` | About an hour once the engine is cold. Parts: 6.9 quarts of premixed 50/50 coolant. Tools: pliers, drain pan, spill-free funnel |
| 2 | `[step] 1. Cool down and drain` | Engine cold. Open the radiator drain cock by hand; it is plastic and takes no tool. Take the cap off to speed the flow |
| 3 | `[step] 2. Refill` | Close the drain cock hand tight. Pour in 6.9 quarts through the funnel |
| 4 | `[step] 3. Bleed the air` | Heater on full hot. Idle until the fan cycles twice. Squeeze the upper hose and top up |
| 5 | `[step] 4. Check the level cold` | Next morning, between LOW and FULL on the overflow tank |
| 6 | `[hazard] Hot coolant` | Never open the cap on a hot engine. Wait until the upper hose can be squeezed by hand |
| 7 | `[hazard] Used coolant disposal` | Coolant drum. Never the floor drain. It tastes sweet and poisons pets |
| 8 | `[train] Why the mix is half water` | Water carries the heat, the glycol stops freezing and boiling |

The Tarn sedan has one part called a drain plug, on the oil pan. This file says *drain cock* so that a milestone 1 row about the drain plug keeps one answer.

`transmission-fluid-service.md`. title: `Automatic transmission fluid drain and fill`, vehicle: `Larch pickup`

| # | Heading | Must say |
|---|---|---|
| 1 | `[task] Overview` | About an hour. Parts: 4.2 quarts of type LV fluid, two plug washers. One drain and fill changes about a third of the fluid. Tools: 14 mm hex bit, 24 mm socket, fluid pump, infrared thermometer |
| 2 | `[step] 1. Warm up and lift` | Drive ten minutes. The lift must be level |
| 3 | `[step] 2. Drain` | 14 mm hex drain plug. New washer. Tighten the drain plug to 35 ft-lb |
| 4 | `[step] 3. Fill` | 24 mm fill plug on the driver's side of the case. Pump fluid in until it runs out. Tighten the fill plug to 29 ft-lb |
| 5 | `[step] 4. Check the level at temperature` | Engine idling in park. The pan must read between 95 and 113 degrees Fahrenheit. A thin stream from the fill hole means full |
| 6 | `[hazard] Hot fluid and a running engine` | Burns. Keep sleeves and hair clear of the driveshaft |
| 7 | `[hazard] Used fluid disposal` | Transmission fluid goes in the used-oil tank |
| 8 | `[train] Why the level is set at temperature` | The fluid expands as it warms, so a cold reading looks low |

`alternator-replacement.md`. title: `Alternator replacement`, vehicle: `Tarn sedan`

| # | Heading | Must say |
|---|---|---|
| 1 | `[task] Overview` | About seventy-five minutes. Parts: one alternator. Tools: 10 mm, 12 mm and 14 mm sockets, belt tool, torque wrench, multimeter |
| 2 | `[step] 1. Disconnect the battery` | "Follow steps 1 and 2 of the 12-volt battery replacement." Then wait three minutes |
| 3 | `[step] 2. Take the belt off` | Turn the tensioner clockwise with the belt tool. The routing sticker is on the radiator support |
| 4 | `[step] 3. Unplug and unbolt` | Unplug the connector. 10 mm nut on the charge cable. Upper bolt 12 mm, lower bolt 14 mm |
| 5 | `[step] 4. Fit the new alternator` | Lower bolt 32 ft-lb. Upper bolt 18 ft-lb. Charge cable nut 7 ft-lb |
| 6 | `[step] 5. Refit and test` | "Refit the belt and the battery cables by reversing steps 1 and 2." Charging voltage 13.8 to 14.6 volts at idle |
| 7 | `[hazard] Live charge cable` | The charge cable is live whenever the battery is connected |
| 8 | `[hazard] Belt and fan` | Keep hands and tools clear. The fan can start with the engine off |
| 9 | `[train] Battery fault or alternator fault` | A rested battery reads 12.6 volts. Under 13.5 volts with the engine running means it is not charging |

`engine-air-filter.md`. title: `Engine air filter replacement`, vehicle: `Larch pickup`

| # | Heading | Must say |
|---|---|---|
| 1 | `[task] Overview` | About ten minutes, no tools. Parts: one filter element |
| 2 | `[step] 1. Open the airbox` | Four clips. Leave the airflow sensor plugged in |
| 3 | `[step] 2. Swap the filter` | Rubber seal faces up. Wipe out the lower box with a damp rag |
| 4 | `[step] 3. Close and check` | All four clips. The seal sits flat all the way round |
| 5 | `[hazard] Debris in the intake` | Never run the engine with the box open. No compressed air on the element while it is in the box |
| 6 | `[train] When the filter is due` | Every 30,000 miles, or 15,000 in dust |

`rear-brake-shoes.md`. title: `Rear brake shoe replacement`, vehicle: `Larch pickup`

| # | Heading | Must say |
|---|---|---|
| 1 | `[task] Overview` | About two hours. Drum brakes. Parts: one shoe set, one hardware kit. Tools: spring pliers, adjuster spoon, 21 mm socket |
| 2 | `[step] 1. Lift and wheel removal` | Chock the front wheels and release the parking brake. Stands under the rear axle tubes |
| 3 | `[step] 2. Remove the drum` | Back the adjuster off through the slot in the backing plate. If it sticks, two M8 bolts in the threaded holes push it off |
| 4 | `[step] 3. Check shoes and drum` | Replace shoes under 1.5 mm of lining. The drum's maximum inside diameter is 297 mm; over that it is replaced |
| 5 | `[step] 4. Replace shoes and springs` | One side at a time, with the other side as the pattern |
| 6 | `[step] 5. Adjust` | Turn the star wheel until the drum just drags, then back it off three clicks |
| 7 | `[step] 6. Finish` | Lug nuts 98 ft-lb in a star pattern. The parking brake lever should hold between 5 and 7 clicks |
| 8 | `[hazard] Brake dust` | The drum holds the dust. Wet the drum and backing plate before pulling it. No compressed air. N95 respirator |
| 9 | `[hazard] Springs` | The springs are under tension. Eye protection |
| 10 | `[train] Why drum brakes adjust themselves` | A lever turns the star wheel each time the brakes are applied in reverse |

`shop-waste.md`. title: `Shop waste and disposal`, vehicle: `all vehicles`. Banner: `SYNTHETIC TEST DOCUMENT. The shop is fictional and every value here is invented. Do not use for real work.`

| # | Heading | Must say |
|---|---|---|
| 1 | `[hazard] Used oil and transmission fluid` | The labelled used-oil tank. Call for a pump-out when the gauge reads three quarters |
| 2 | `[hazard] Coolant` | The blue coolant drum. Never mixed with oil |
| 3 | `[hazard] Brake fluid` | The brake-fluid jug on the shelf above the parts washer |
| 4 | `[hazard] Old batteries` | On the battery pallet, upright, no more than two high |
| 5 | `[hazard] Filters and rags` | Filters drain twelve hours, then the filter drum. Oily rags in the red metal can with the lid closed |
| 6 | `[task] Friday waste check` | Every Friday: tank gauge, drum levels, pallet count, sign the log |
| 7 | `[train] Why wastes are kept apart` | Mixed waste cannot be recycled and costs more to haul |

`lift-operation.md`. title: `Two-post lift operation`, vehicle: `all vehicles`. Same shop banner as `shop-waste.md`.

| # | Heading | Must say |
|---|---|---|
| 1 | `[task] Daily lift check` | Before first use each day: cables, locks, arm restraints, floor bolts. Sign the sheet |
| 2 | `[step] 1. Position the vehicle` | Centred between the posts. Pads on the lift points shown on the door placard |
| 3 | `[step] 2. Raise and lock` | Twelve inches, shake test, then up to height and down onto the locks |
| 4 | `[step] 3. Lower` | Raise two inches, pull the lock release, clear the area, lower, swing the arms out |
| 5 | `[hazard] Lift capacity` | Bays 1 and 2 hold 9,000 pounds. Bay 3 holds 12,000 pounds. A loaded pickup goes on bay 3 |
| 6 | `[hazard] Heavy parts off a raised vehicle` | Put tall stands under the far end before a heavy part comes off |
| 7 | `[train] Why the locks carry the load` | Hydraulic pressure can bleed down; a lock cannot |

- [ ] **Step 8: Run the suite**

Run: `.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -t .`
Expected: `Ran 84 tests`, `OK`

- [ ] **Step 9: Commit**

```bash
git add app/db.py tests/test_db.py tests/test_corpus.py corpus/
git commit -m "Corpus: ten more synthetic documents and a second vehicle"
```

---

### Task 2: The real document

**Files:**
- Create: `corpus/sources/osha-shib-072606.pdf`, `corpus/sources/osha-shib-072606.txt`
- Create: `corpus/osha-brake-clutch-asbestos.md`
- Create: `evals/anchor.py`, `tests/test_anchor.py`
- Modify: `tests/test_corpus.py`

**Interfaces:**
- Produces: `anchor.DOC = "osha-brake-clutch-asbestos"`, `anchor.OMITTED` (line ranges of the source that are in no chunk), `anchor.squash(text) -> str` (all whitespace and hyphens removed), `anchor.body_text(source, omitted=OMITTED) -> str`, `anchor.missing(lines, source, omitted=OMITTED) -> list[str]`.

- [ ] **Step 1: Download into an empty folder, check the file, extract the text**

One command block, run from the repo root, because the folder names do not survive between shell calls. The bulletin is set in two columns and a plain `pdftotext` interleaves them; cropping each half of each page reads cleanly.

```bash
R="$(pwd)" && S="$(mktemp -d)" && cd "$S" \
  && curl -fsSL -o SHIB072606.pdf https://www.osha.gov/sites/default/files/publications/SHIB072606.pdf \
  && head -c 5 SHIB072606.pdf && echo && shasum -a 256 SHIB072606.pdf \
  && for p in 1 2 3 4 5; do for x in 0 306; do
       pdftotext -f $p -l $p -x $x -y 0 -W 306 -H 792 SHIB072606.pdf -
     done; done > osha-shib-072606.txt \
  && shasum -a 256 osha-shib-072606.txt && wc -w osha-shib-072606.txt \
  && mkdir -p "$R/corpus/sources" \
  && cp SHIB072606.pdf "$R/corpus/sources/osha-shib-072606.pdf" \
  && cp osha-shib-072606.txt "$R/corpus/sources/"
```

Expected, in order: `%PDF-`, then `e1d617cf6a591f8ea33e98ac05d503fcc47ddc2aed5560953092ff320cb25fc2`, then `1cc1268ff4f96d1f094367ac0d698ee5e85e1c3f1b0f4966f2cd2374b16825e9`, then 2665 words.

If `curl` is refused (the site turns some clients away), open the URL in a browser, save the file into `$S` as `SHIB072606.pdf`, and run the rest. If the first hash differs, OSHA has republished the file: stop and tell Travis, because every line number and quote below was checked against this exact file.

- [ ] **Step 2: Write the failing tests for the comparison helpers**

Create `tests/test_anchor.py`:

```python
import unittest

from evals import anchor

SOURCE = "MASTHEAD\nDry brushing is pro-\nhibited.\n3\nUse a HEPA-filtered vacuum.\n"
OMIT = ((1, 1),)


class Squash(unittest.TestCase):
    def test_line_breaks_hyphens_and_page_numbers_do_not_matter(self):
        self.assertEqual(
            anchor.squash(anchor.body_text(SOURCE, OMIT)),
            "Drybrushingisprohibited.UseaHEPAfilteredvacuum.",
        )

    def test_omitted_lines_are_counted_from_one(self):
        self.assertNotIn("MASTHEAD", anchor.body_text(SOURCE, OMIT))
        self.assertIn("MASTHEAD", anchor.body_text(SOURCE, ()))


class Missing(unittest.TestCase):
    def test_a_line_that_is_in_the_source_is_not_reported(self):
        self.assertEqual(anchor.missing(["Dry brushing is prohibited."], SOURCE, OMIT), [])

    def test_a_changed_word_is_reported(self):
        changed = ["Dry brushing is allowed."]
        self.assertEqual(anchor.missing(changed, SOURCE, OMIT), changed)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 3: Run it and watch it fail**

Run: `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_anchor -v`
Expected: ERROR, `cannot import name 'anchor' from 'evals'`

- [ ] **Step 4: Write the helpers**

Create `evals/anchor.py`:

```python
"""The real document: comparing text against its source word for word."""

import re

DOC = "osha-brake-clutch-asbestos"

# Lines of corpus/sources/osha-shib-072606.txt that are in no chunk, as (first, last) counted
# from 1. tests/test_corpus.py pins that file by hash, so these numbers cannot drift.
OMITTED = (
    (1, 11),  # the page 1 masthead, left half
    (42, 80),  # footnotes (left half), masthead (right half), and the notice box
    (94, 99),  # footnotes (right half), which land in the middle of a sentence
)


def squash(text):
    """The text with every space, line break and hyphen removed, so only the words are compared."""
    return re.sub(r"[\s\-]+", "", text)


def body_text(source, omitted=OMITTED):
    """The extracted text without the omitted lines and the page numbers."""
    skip = {n for first, last in omitted for n in range(first, last + 1)}
    # Split on "\n" only. The extraction ends each page with a form feed, and splitlines()
    # would count that as a line break and shift every number after it.
    kept = (
        line
        for n, line in enumerate(source.split("\n"), 1)
        if n not in skip and not re.fullmatch(r"\d", line.strip())
    )
    return "\n".join(kept)


def missing(lines, source, omitted=OMITTED):
    """The lines that are not in the source word for word."""
    whole = squash(body_text(source, omitted))
    return [line for line in lines if squash(line) not in whole]
```

- [ ] **Step 5: Run it**

Run: `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_anchor -v`
Expected: 4 tests, `OK`

- [ ] **Step 6: Write the failing tests for the document**

In `tests/test_corpus.py`, add `"osha-brake-clutch-asbestos": 9,` to `CHUNKS`, add `from evals import anchor` to the imports, and add this class:

```python
SOURCES = {
    "osha-shib-072606.pdf": "e1d617cf6a591f8ea33e98ac05d503fcc47ddc2aed5560953092ff320cb25fc2",
    "osha-shib-072606.txt": "1cc1268ff4f96d1f094367ac0d698ee5e85e1c3f1b0f4966f2cd2374b16825e9",
}


class RealDocument(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (CORPUS / "sources" / "osha-shib-072606.txt").read_text(encoding="utf-8")
        cls.chunks = [c for c in db.read_corpus(CORPUS) if c["doc"] == anchor.DOC]
        cls.lines = [c["section"] for c in cls.chunks]
        cls.lines += [line for c in cls.chunks for line in c["body"].splitlines() if line.strip()]

    def test_the_stored_files_are_the_ones_that_were_checked(self):
        for name, digest in SOURCES.items():
            data = (CORPUS / "sources" / name).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), digest, name)

    def test_it_names_its_source_and_the_day_it_was_fetched(self):
        text = (CORPUS / f"{anchor.DOC}.md").read_text(encoding="utf-8")
        self.assertIn(
            "\nsource_url: https://www.osha.gov/sites/default/files/publications/SHIB072606.pdf\n",
            text,
        )
        self.assertRegex(text, r"\nretrieved: 2026-10-\d\d\n")

    def test_every_line_of_every_chunk_is_in_the_source_word_for_word(self):
        self.assertGreater(len(self.lines), 40)  # a check over no lines would pass
        self.assertEqual(anchor.missing(self.lines, self.source), [])

    def test_the_chunks_are_the_whole_body_in_order_with_nothing_left_out(self):
        chunks = "\n".join(f"{c['section']}\n{c['body']}" for c in self.chunks)
        self.assertEqual(anchor.squash(chunks), anchor.squash(anchor.body_text(self.source)))

    def test_the_check_catches_a_changed_word(self):
        changed = [line.replace("prohibited", "allowed") for line in self.lines if "prohibited" in line]
        self.assertTrue(changed)
        self.assertEqual(anchor.missing(changed, self.source), changed)
```

- [ ] **Step 7: Run it and watch it fail**

Run: `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_corpus -v`
Expected: the chunk count test fails, and four `RealDocument` tests fail or error because there is no `.md` yet. `test_the_stored_files_are_the_ones_that_were_checked` passes.

- [ ] **Step 8: Write `corpus/osha-brake-clutch-asbestos.md`**

Front matter and preamble, exactly:

```markdown
---
title: Asbestos-Automotive Brake and Clutch Repair Work
vehicle: all vehicles
source_url: https://www.osha.gov/sites/default/files/publications/SHIB072606.pdf
publisher: US Department of Labor, Occupational Safety and Health Administration, SHIB 07-26-06
retrieved: 2026-10-09
---

REAL PUBLIC DOCUMENT. A work of the US government, copied word for word from the source above, including its misprints. The page 1 masthead, notice box and footnotes are left out, and so are the page numbers. The type tags in the headings are ours.
```

Then nine sections. The heading text is the bulletin's own; the type tag is ours. Line numbers are lines of `corpus/sources/osha-shib-072606.txt`.

| # | Heading | Body: source lines |
|---|---|---|
| 1 | `[train] Purpose` (line 12) | 13 to 32, ending "contact with asbestos fibers.1" |
| 2 | `[train] Background` (line 33) | 34 to 41, then 82 to 93 and 101 to 102: two paragraphs, the second ending "OSHA Directive CPL 2-2.63 (revised)." |
| 3 | `[hazard] OSHA Work Practices and Engineering Controls / OSHA Methods` (lines 103 to 104) | 105 to 134 |
| 4 | `[task] Negative pressure enclosure/HEPA vacuum system method` (lines 135 to 136) | 137 to 207: the lead-in, steps 1 to 7, and the two paragraphs ending "when changing vacuum unit filters." |
| 5 | `[task] Low pressure/wet cleaning method` (line 208) | 209 to 245: the lead-in and steps 1 to 9 |
| 6 | `[task] Wet method` (line 246) | 247 to 288: one paragraph, steps 1 to 5, and the paragraph ending "as they are removed from the assembly." |
| 7 | `[train] Equivalent methods` (line 289) | 290 to 333, including the spray can/solvent steps 1 to 5 |
| 8 | `[hazard] Best Practices` (line 334) | 335 to 397 |
| 9 | `[train] Conclusion` (line 398) | 399 to the end |

Rules for the body text: one paragraph or one numbered step per line. Copy every character, including footnote marks (`do-it-yourselfers*`, `fibers.1`) and misprints (`theses practices`). Every line outside `anchor.OMITTED` goes into a chunk; nothing is skipped because it looks unimportant. Change only two things: join the lines of a paragraph, and put back a hyphen that the line break swallowed (`OSHAapproved` becomes `OSHA-approved`, `timeweighted` becomes `time-weighted`).

- [ ] **Step 9: Run the suite**

Run: `.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -t .`
Expected: `Ran 93 tests`, `OK`. If a test names a line or the two texts differ, fix the `.md`, never the `.txt`.

- [ ] **Step 10: Commit**

```bash
git add corpus/ evals/anchor.py tests/test_anchor.py tests/test_corpus.py
git commit -m "Corpus: one real public document, equal to its source word for word"
```

---

### Task 3: Question rows and their checker

**Files:**
- Create: `evals/questions.py`, `tests/test_questions.py`

**Interfaces:**
- Consumes: chunk dicts from `db.read_corpus` (`id, doc, title, vehicle`).
- Produces: `questions.read(path) -> list[dict]`, `questions.problems(rows, chunks) -> list[str]`, `questions.check(rows, chunks)` (raises `ValueError`), `questions.vehicle_word(vehicle) -> str`, `questions.vehicle_gap(rows, chunks) -> (float, float)`, and the constants `KINDS`, `TYPES`, `BY`, `SUBS`.

A row:

```json
{"id": "q017", "kind": "confuser", "sub": "cross_vehicle", "type": "step", "text": "how tight do the front caliper bracket bolts go on the larch", "gold": ["front-brake-pads-larch#6"], "by": "author"}
```

| Field | Meaning |
|---|---|
| `id` | A name. Milestone 1 rows keep theirs (`p01`); new rows are `q001` onward. The id no longer says the kind |
| `kind` | `paraphrase`, `direct`, `confuser`, `unanswerable` |
| `sub` | Required for a confuser (`front_rear`, `cross_vehicle`, `same_part_other_job`, `two_values`, `cross_reference`, `synthetic_vs_real`) and for an unanswerable row (`off_topic`, `job_absent`, `detail_absent`). Not allowed otherwise |
| `type` | The label the author expects from Jev: `train`, `task`, `step`, `hazard`, or `other` for an unanswerable row |
| `text` | Lower case |
| `gold` | Every chunk that answers the question. Empty for an unanswerable row |
| `by` | `m1` (a milestone 1 row), `author` (written by someone who had read the passages) or `blind` (written from titles and headings only) |
| `job` | Optional, on a `task` row that asks for a whole job: the document whose steps are the answer. Milestone 3 scores these by steps |

The vehicle rule: when a gold chunk comes from one vehicle's document, the question names that vehicle (`tarn`, `larch`) and no other. This stands in for a work order; nothing in the pipeline knows which car is in the bay. Unanswerable rows about a job name a vehicle just as often, and `vehicle_gap` measures that: if only answerable questions named a vehicle, the word itself would give the answer away.

- [ ] **Step 1: Write the failing tests**

Create `tests/test_questions.py`:

```python
import tempfile
import unittest
from pathlib import Path

from evals import questions


def chunk(id, title, vehicle):
    return {"id": id, "doc": id.split("#")[0], "title": title, "vehicle": vehicle}


CHUNKS = [
    chunk("front#1", "Front pads", "Tarn sedan"),
    chunk("front-larch#1", "Front pads", "Larch pickup"),
    chunk("battery#1", "Battery", "Tarn sedan"),
    chunk("safety#1", "Shop safety", "all vehicles"),
]


def row(**changes):
    base = {
        "id": "q001",
        "kind": "direct",
        "type": "step",
        "text": "what is the battery torque on the tarn",
        "gold": ["battery#1"],
        "by": "author",
    }
    return {**base, **changes}


class Problems(unittest.TestCase):
    def test_a_sound_row_has_none(self):
        self.assertEqual(questions.problems([row()], CHUNKS), [])

    def test_each_authoring_error_is_named(self):
        cases = [
            ({"kind": "easy"}, "kind"),
            ({"type": "note"}, "type"),
            ({"by": "me"}, "by"),
            ({"text": "What is the torque on the tarn"}, "lower case"),
            ({"gold": ["battery#9"]}, "do not exist"),
            ({"gold": []}, "empty gold"),
            ({"kind": "unanswerable", "sub": "off_topic"}, "empty gold"),
            ({"kind": "confuser"}, "sub must be"),
            ({"sub": "front_rear"}, "takes no sub"),
            ({"type": "other"}, "'other'"),
            ({"job": "battery"}, "job"),
            ({"note": "x"}, "unknown fields"),
        ]
        for changes, expected in cases:
            with self.subTest(changes=changes):
                found = questions.problems([row(**changes)], CHUNKS)
                self.assertTrue(any(expected in line for line in found), found)

    def test_ids_and_questions_are_unique(self):
        self.assertEqual(len(questions.problems([row(), row()], CHUNKS)), 2)

    def test_a_whole_job_row_names_its_document(self):
        self.assertEqual(questions.problems([row(type="task", job="battery")], CHUNKS), [])

    def test_a_question_about_one_vehicles_document_must_name_that_vehicle(self):
        found = questions.problems([row(text="what is the battery torque")], CHUNKS)
        self.assertIn("tarn", found[0])

    def test_naming_the_other_vehicle_is_an_error(self):
        wrong = row(text="front pad torque on the larch", gold=["front#1"])
        self.assertTrue(questions.problems([wrong], CHUNKS))

    def test_gold_cannot_span_two_vehicles(self):
        both = row(text="front pad torque on the tarn", gold=["front#1", "front-larch#1"])
        self.assertTrue(questions.problems([both], CHUNKS))

    def test_a_question_names_at_most_one_vehicle(self):
        found = questions.problems([row(text="is the tarn like the larch")], CHUNKS)
        self.assertIn("more than one vehicle", found[0])

    def test_gold_may_add_a_shop_wide_passage(self):
        self.assertEqual(questions.problems([row(gold=["battery#1", "safety#1"])], CHUNKS), [])

    def test_a_shop_wide_question_names_no_vehicle(self):
        shop = row(text="where do oily rags go", gold=["safety#1"], type="hazard")
        self.assertEqual(questions.problems([shop], CHUNKS), [])

    def test_check_raises_with_every_problem(self):
        with self.assertRaises(ValueError) as caught:
            questions.check([row(kind="easy", by="me")], CHUNKS)
        self.assertEqual(len(str(caught.exception).splitlines()), 2)


class VehicleGap(unittest.TestCase):
    def test_it_compares_answerable_rows_with_on_topic_unanswerable_rows(self):
        rows = [
            row(),
            row(id="q2", text="where do oily rags go", gold=["safety#1"]),
            row(id="q3", kind="unanswerable", sub="job_absent", gold=[],
                text="how do i change the clutch on the tarn"),
            row(id="q4", kind="unanswerable", sub="off_topic", gold=[], text="what is for lunch"),
        ]
        self.assertEqual(questions.vehicle_gap(rows, CHUNKS), (0.5, 1.0))

    def test_an_empty_group_counts_as_zero(self):
        self.assertEqual(questions.vehicle_gap([], CHUNKS), (0.0, 0.0))


class Read(unittest.TestCase):
    def test_blank_lines_are_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "rows.jsonl"
            path.write_text('{"id": "a"}\n\n{"id": "b"}\n', encoding="utf-8")
            self.assertEqual([r["id"] for r in questions.read(path)], ["a", "b"])


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run it and watch it fail**

Run: `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_questions -v`
Expected: ERROR, `cannot import name 'questions' from 'evals'`

- [ ] **Step 3: Write the module**

Create `evals/questions.py`:

```python
"""Question rows: what a row may hold, and every way an authored row can be wrong."""

import json
import re
from pathlib import Path

KINDS = ("paraphrase", "direct", "confuser", "unanswerable")
TYPES = ("train", "task", "step", "hazard", "other")
BY = ("m1", "author", "blind")
SUBS = {
    "confuser": (
        "front_rear",
        "cross_vehicle",
        "same_part_other_job",
        "two_values",
        "cross_reference",
        "synthetic_vs_real",
    ),
    "unanswerable": ("off_topic", "job_absent", "detail_absent"),
}
REQUIRED = ("id", "kind", "type", "text", "gold", "by")
OPTIONAL = ("sub", "job")
SHARED = "all vehicles"


def read(path):
    """The rows of a .jsonl file, in file order."""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def vehicle_word(vehicle):
    """The one word a question uses to name a vehicle: 'tarn' for 'Tarn sedan'."""
    return vehicle.split()[0].lower()


def _owner(chunk):
    """The vehicle word of a chunk whose document is for one vehicle, else None."""
    return vehicle_word(chunk["vehicle"]) if chunk["vehicle"] not in ("", SHARED) else None


def _row_problems(row, by_id, named):
    if row["kind"] not in KINDS:
        yield f"kind {row['kind']!r} is not one of {KINDS}"
    if row["type"] not in TYPES:
        yield f"type {row['type']!r} is not one of {TYPES}"
    if row["by"] not in BY:
        yield f"by {row['by']!r} is not one of {BY}"
    text, gold = row["text"], row["gold"]
    if not isinstance(text, str) or not text or text != text.strip().lower():
        yield "the text must be non-empty, lower case, with no space at either end"
        return
    if not isinstance(gold, list) or len(set(gold)) != len(gold):
        yield "gold must be a list with no repeats"
        return
    unknown = [g for g in gold if g not in by_id]
    if unknown:
        yield f"gold names chunks that do not exist: {unknown}"
        return
    if (row["kind"] == "unanswerable") != (not gold):
        yield "an unanswerable row has an empty gold list, and no other row does"
    if row["type"] == "other" and row["kind"] != "unanswerable":
        yield "type 'other' is for unanswerable rows"
    allowed = SUBS.get(row["kind"])
    if allowed is None and "sub" in row:
        yield f"a {row['kind']} row takes no sub"
    if allowed is not None and row.get("sub") not in allowed:
        yield f"sub must be one of {allowed}"
    if "job" in row and (
        row["type"] != "task" or row["job"] not in {by_id[g]["doc"] for g in gold}
    ):
        yield "job is for a task row and names the document of one of its gold chunks"
    spoken = set(re.findall(r"[a-z0-9]+", text)) & named
    owners = {_owner(by_id[g]) for g in gold} - {None}
    if len(spoken) > 1:
        yield f"the question names more than one vehicle: {sorted(spoken)}"
    elif owners - spoken:
        yield (
            f"gold has a passage for the {sorted(owners - spoken)[0]}, "
            "so the question must name that vehicle and no other"
        )


def problems(rows, chunks):
    """Every authoring error in `rows`, one readable line each. Empty when the set is sound."""
    by_id = {c["id"]: c for c in chunks}
    named = {_owner(c) for c in chunks} - {None}
    found, ids, texts = [], set(), set()
    for n, row in enumerate(rows, 1):
        name = row.get("id") or f"row {n}"
        missing = [f for f in REQUIRED if f not in row]
        extra = sorted(set(row) - set(REQUIRED) - set(OPTIONAL))
        if missing or extra:
            found.append(f"{name}: missing fields {missing}, unknown fields {extra}")
            continue
        if str(row["id"]) in ids:
            found.append(f"{name}: the id is used twice")
        if str(row["text"]) in texts:
            found.append(f"{name}: the same question appears twice")
        ids.add(str(row["id"]))
        texts.add(str(row["text"]))
        found.extend(f"{name}: {problem}" for problem in _row_problems(row, by_id, named))
    return found


def check(rows, chunks):
    """Raise with every problem listed. Run before any row is scored."""
    found = problems(rows, chunks)
    if found:
        raise ValueError("\n".join(found))


def vehicle_gap(rows, chunks):
    """How often a question names a vehicle: (answerable rows, on-topic unanswerable rows).

    If the two rates differ, "names a vehicle" tells an answerable question from an unanswerable
    one, and a pipeline can refuse correctly without reading a passage.
    """
    named = {_owner(c) for c in chunks} - {None}
    names = lambda row: bool(set(re.findall(r"[a-z0-9]+", row["text"])) & named)
    rate = lambda group: sum(map(names, group)) / len(group) if group else 0.0
    answerable = [r for r in rows if r["gold"]]
    absent = [r for r in rows if not r["gold"] and r.get("sub") != "off_topic"]
    return rate(answerable), rate(absent)
```

- [ ] **Step 4: Run it**

Run: `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_questions -v`
Expected: 14 tests, `OK`

- [ ] **Step 5: Commit**

```bash
git add evals/questions.py tests/test_questions.py
git commit -m "Question rows: the fields, the vehicle rule and a checker that names every error"
```

---

### Task 4: The paraphrase rule

**Files:**
- Create: `evals/paraphrase.py`, `tests/test_paraphrase.py`, `evals/exempt.txt`

**Interfaces:**
- Consumes: `retrieve.terms(question)` from `app/retrieve.py`; chunk dicts with `section` and `body`.
- Produces: `paraphrase.own_terms(question, exempt) -> list[str]`, `paraphrase.shared(question, chunk, exempt) -> list[str]`, `paraphrase.problems(rows, chunks, exempt) -> list[str]`, `paraphrase.read_exempt(path) -> list[str]`.

Words are compared the way the search index compares them (the same FTS5 `porter` tokenizer), so `bolts` and `bolt` are one word and a changed ending cannot hide a copied one. Both known answers below were checked against the frozen corpus files on 2026-10-09.

- [ ] **Step 1: Write the failing tests**

Create `tests/test_paraphrase.py`:

```python
import tempfile
import unittest
from pathlib import Path

from app import db
from evals import paraphrase

ROOT = Path(__file__).resolve().parent.parent
PARTS = ["front", "caliper", "bracket", "bolt", "oil", "filter", "tarn"]


class Rule(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chunks = {c["id"]: c for c in db.read_corpus(ROOT / "corpus")}

    def test_a_true_paraphrase_shares_nothing_with_its_passage(self):
        question = "how tight do the front caliper bracket bolts go on the tarn"
        self.assertEqual(paraphrase.own_terms(question, PARTS), ["tight"])
        self.assertEqual(
            paraphrase.shared(question, self.chunks["front-brake-pads#6"], PARTS), []
        )

    def test_a_question_that_reuses_the_passages_words_is_caught(self):
        # Milestone 1 labelled this row a paraphrase.
        question = "do i use a wrench to snug up the new oil filter"
        self.assertEqual(
            paraphrase.shared(question, self.chunks["oil-change#4"], PARTS),
            ["use", "wrench", "new"],
        )

    def test_a_changed_ending_does_not_hide_a_shared_word(self):
        chunk = {"section": "Drain", "body": "Tighten the drain plug."}
        self.assertEqual(
            paraphrase.shared("am i tightening the plugs", chunk, []), ["tightening", "plugs"]
        )


class Problems(unittest.TestCase):
    CHUNKS = [{"id": "oil#1", "section": "Drain", "body": "Tighten the drain plug to 30 ft-lb."}]

    def rows(self, text, kind="paraphrase"):
        return [{"id": "q1", "kind": kind, "text": text, "gold": ["oil#1"]}]

    def test_a_paraphrase_that_shares_a_word_is_reported(self):
        found = paraphrase.problems(self.rows("how far do i tighten the plug"), self.CHUNKS, ["plug"])
        self.assertEqual(found, ["q1: shares ['tighten'] with oil#1"])

    def test_a_paraphrase_made_only_of_exempt_words_is_reported(self):
        found = paraphrase.problems(self.rows("the drain plug"), self.CHUNKS, ["drain", "plug"])
        self.assertEqual(found, ["q1: every word is exempt, so this is a direct question"])

    def test_other_kinds_are_not_held_to_the_rule(self):
        rows = self.rows("tighten the drain plug", kind="direct")
        self.assertEqual(paraphrase.problems(rows, self.CHUNKS, []), [])


class ReadExempt(unittest.TestCase):
    def test_comments_and_blank_lines_are_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "exempt.txt"
            path.write_text("# parts\nbolt\n\ncaliper\n", encoding="utf-8")
            self.assertEqual(paraphrase.read_exempt(path), ["bolt", "caliper"])


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run it and watch it fail**

Run: `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_paraphrase -v`
Expected: ERROR, `cannot import name 'paraphrase' from 'evals'`

- [ ] **Step 3: Write the module**

Create `evals/paraphrase.py`:

```python
"""The rule that keeps paraphrase rows honest.

A paraphrase may share with its answer passage only words on the exempt list: part, tool, fluid
and vehicle names, and side words. Words are compared the way the search index compares them, so
`bolts` and `bolt` are one word.
"""

import sqlite3
from contextlib import contextmanager
from pathlib import Path

from app import retrieve


@contextmanager
def _index(text):
    """A function that says whether a search term occurs in `text`, as the search index would."""
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute("create virtual table t using fts5(text, tokenize='porter unicode61')")
        conn.execute("insert into t values (?)", (text,))
        yield lambda term: (
            conn.execute("select 1 from t where t match ?", (f'"{term}"',)).fetchone()
            is not None
        )
    finally:
        conn.close()


def own_terms(question, exempt):
    """The question's search terms that are not exempt: the words that make it a paraphrase."""
    with _index(" ".join(exempt)) as is_exempt:
        return [t for t in dict.fromkeys(retrieve.terms(question)) if not is_exempt(t)]


def shared(question, chunk, exempt):
    """The question's non-exempt terms that also occur in the chunk's heading or body."""
    with _index(f"{chunk['section']}\n{chunk['body']}") as in_chunk:
        return [t for t in own_terms(question, exempt) if in_chunk(t)]


def problems(rows, chunks, exempt):
    """One line for each way a paraphrase row breaks the rule."""
    by_id = {c["id"]: c for c in chunks}
    found = []
    for row in rows:
        if row["kind"] != "paraphrase":
            continue
        if not own_terms(row["text"], exempt):
            found.append(f"{row['id']}: every word is exempt, so this is a direct question")
        for gold in row["gold"]:
            words = shared(row["text"], by_id[gold], exempt)
            if words:
                found.append(f"{row['id']}: shares {words} with {gold}")
    return found


def read_exempt(path):
    """The exempt words: one per line, `#` starts a comment."""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.startswith("#")]
```

- [ ] **Step 4: Run it**

Run: `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_paraphrase -v`
Expected: 7 tests, `OK`

- [ ] **Step 5: Write the exempt list**

Create `evals/exempt.txt`, one word per line under these comments. Names only: a part, a tool, a fluid, a vehicle, a side. Never a verb, an adjective, a number, a unit or a measure word. Add a word only when a mechanic could not ask the question without it. A word that any passage uses as an action stays off the list even when it is also a part or a side: `lift`, `lower`, `bleed`, `left`, `right` and `screw` are off for that reason, so a question that needs one of them counts as direct. One exception is kept on the list: `plug` is an action in one passage (plugging in the memory saver) and a part in six. The rule errs that way on purpose: calling a paraphrase direct costs a row, and calling a copied question a paraphrase flatters every later number.

The design says this list is built from headings and front matter. It is kept by hand here, because most part names appear only in passage text. The lock records its hash (Task 5), so it cannot change once the split exists.

```text
# vehicles and sides
tarn
larch
sedan
pickup
truck
car
front
rear
inner
outer
upper
# brakes and wheels
brake
pad
shoe
rotor
drum
caliper
bracket
piston
slide
pin
bolt
nut
lug
wheel
hose
shim
sensor
spring
adjuster
# engine, fluids and electrics
engine
oil
filter
cartridge
cap
plug
washer
ring
gasket
dipstick
skid
plate
coolant
radiator
fluid
reservoir
transmission
airbox
battery
cable
terminal
alternator
belt
tensioner
asbestos
# tools and shop things
jack
stand
socket
wrench
tank
can
vacuum
respirator
```

Task 7 adds the test that no verb or measure word is on this list.

- [ ] **Step 6: Commit**

```bash
git add evals/paraphrase.py tests/test_paraphrase.py evals/exempt.txt
git commit -m "Paraphrase rule: a paraphrase shares only exempt words with its passage"
```

---

### Task 5: The split and its lock

**Files:**
- Create: `evals/split.py`, `tests/test_split.py`

**Interfaces:**
- Consumes: `questions.read`, `questions.check`, `questions.vehicle_gap`, `paraphrase.problems`, `paraphrase.read_exempt`, `db.read_corpus`.
- Produces: `split.TEST_QUOTA`, `split.WIDEST_VEHICLE_GAP`, `split.paths(root) -> dict` (keys `pool, dev, test, lock, freeze, exempt, m1`), `split.assign(rows, salt) -> {"dev": [ids], "test": [ids]}`, `split.lock(salt, root)`, `split.verify(root)`, `split.load(name, root) -> list[dict]`, `split.structure_rows(root) -> list[dict]`.

The split is by hash, salted with a word that Travis supplies after the pool is final. Within each kind, the new rows with the smallest `sha256("<word>:<id>")` go to test, up to the quota: 40 paraphrases, 20 direct, 20 confusers, 20 unanswerable. The rest are dev. A milestone 1 row is always dev.

The lock records the word, a hash of the corpus, a hash of the exempt list, the dev ids and a hash of every test row. A dev row may be corrected later (that is what dev is for); a test row may not. `load("test")` stays shut until `evals/freeze.json` names this lock by its hash; milestone 5 writes that file.

- [ ] **Step 1: Write the failing tests**

Create `tests/test_split.py`:

```python
import hashlib
import json
import random
import tempfile
import unittest
from pathlib import Path

from evals import questions, split

DOC = """---
title: Shop notes
vehicle: all vehicles
---

## [step] Bolts

Tighten the bolts to 79 ft-lb.
"""
TARN = DOC.replace("Shop notes", "Tarn notes").replace("all vehicles", "Tarn sedan")


def pool():
    rows = [
        {"id": f"m{i}", "kind": "direct", "type": "step", "text": f"old question {i}",
         "gold": ["notes#1"], "by": "m1"}
        for i in range(3)
    ]
    for kind, count in (("paraphrase", 45), ("direct", 22), ("confuser", 22), ("unanswerable", 22)):
        for i in range(count):
            row = {"id": f"{kind[0]}{i:03}", "kind": kind, "type": "step",
                   "text": f"{kind} question {i}", "gold": ["notes#1"], "by": "author"}
            if kind == "confuser":
                row["sub"] = "two_values"
            if kind == "unanswerable":
                row.update(gold=[], sub="detail_absent")
            rows.append(row)
    return rows


def dump(rows):
    return "".join(json.dumps(r) + "\n" for r in rows)


class Assign(unittest.TestCase):
    def test_the_test_set_has_its_quota_of_each_kind(self):
        rows = {r["id"]: r for r in pool()}
        test = split.assign(list(rows.values()), "alder")["test"]
        counts = {k: sum(rows[i]["kind"] == k for i in test) for k in split.TEST_QUOTA}
        self.assertEqual(counts, split.TEST_QUOTA)

    def test_a_milestone_1_row_is_never_a_test_row(self):
        done = split.assign(pool(), "alder")
        self.assertLessEqual({"m0", "m1", "m2"}, set(done["dev"]))
        self.assertEqual(len(done["dev"]) + len(done["test"]), len(pool()))

    def test_the_split_does_not_depend_on_row_order(self):
        rows = pool()
        shuffled = random.Random(7).sample(rows, len(rows))
        self.assertEqual(split.assign(rows, "alder"), split.assign(shuffled, "alder"))

    def test_a_different_word_gives_a_different_split(self):
        self.assertNotEqual(split.assign(pool(), "alder"), split.assign(pool(), "birch"))

    def test_the_split_needs_a_word(self):
        with self.assertRaises(ValueError):
            split.assign(pool(), "")

    def test_too_few_new_rows_is_an_error(self):
        with self.assertRaises(ValueError):
            split.assign([r for r in pool() if r["kind"] != "confuser"], "alder")


class Lock(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.root = Path(self.dir.name)
        (self.root / "corpus").mkdir()
        (self.root / "evals").mkdir()
        (self.root / "corpus" / "notes.md").write_text(DOC, encoding="utf-8")
        self.p = split.paths(self.root)
        self.p["exempt"].write_text("bolt\n", encoding="utf-8")
        self.p["m1"].write_text(dump({"id": f"m{i}"} for i in range(3)), encoding="utf-8")
        self.p["pool"].write_text(dump(pool()), encoding="utf-8")

    def test_structure_rows_reads_the_pool_before_the_lock_and_both_files_after(self):
        self.assertEqual(len(split.structure_rows(self.root)), 114)
        split.lock("alder", self.root)
        self.assertEqual(len(split.structure_rows(self.root)), 114)

    def test_locking_writes_both_files_and_removes_the_pool(self):
        split.lock("alder", self.root)
        self.assertFalse(self.p["pool"].exists())
        self.assertEqual(len(split.load("dev", self.root)), 14)
        self.assertEqual(len(questions.read(self.p["test"])), 100)

    def test_the_test_rows_are_closed_until_the_freeze_names_this_lock(self):
        split.lock("alder", self.root)
        with self.assertRaises(RuntimeError):
            split.load("test", self.root)
        self.p["freeze"].write_text("{}", encoding="utf-8")
        with self.assertRaises(RuntimeError):
            split.load("test", self.root)
        digest = hashlib.sha256(self.p["lock"].read_bytes()).hexdigest()
        self.p["freeze"].write_text(json.dumps({"lock": digest}), encoding="utf-8")
        self.assertEqual(len(split.load("test", self.root)), 100)

    def test_the_split_is_locked_once(self):
        split.lock("alder", self.root)
        with self.assertRaises(FileExistsError):
            split.lock("birch", self.root)

    def test_an_edited_test_row_is_refused(self):
        split.lock("alder", self.root)
        rows = questions.read(self.p["test"])
        rows[0]["text"] += " really"
        self.p["test"].write_text(dump(rows), encoding="utf-8")
        with self.assertRaises(RuntimeError):
            split.load("dev", self.root)

    def test_a_corpus_change_after_the_lock_is_refused(self):
        split.lock("alder", self.root)
        changed = DOC + "\n## [step] More\n\nText.\n"
        (self.root / "corpus" / "notes.md").write_text(changed, encoding="utf-8")
        with self.assertRaises(RuntimeError):
            split.load("dev", self.root)

    def test_an_exempt_list_change_after_the_lock_is_refused(self):
        split.lock("alder", self.root)
        self.p["exempt"].write_text("bolt\ntighten\n", encoding="utf-8")
        with self.assertRaises(RuntimeError):
            split.load("dev", self.root)

    def test_a_dev_row_can_be_corrected_but_not_added_or_removed(self):
        split.lock("alder", self.root)
        rows = questions.read(self.p["dev"])
        rows[0]["text"] += " please"
        self.p["dev"].write_text(dump(rows), encoding="utf-8")
        self.assertEqual(len(split.load("dev", self.root)), 14)
        self.p["dev"].write_text(dump(rows[1:]), encoding="utf-8")
        with self.assertRaises(RuntimeError):
            split.load("dev", self.root)

    def test_a_pool_with_a_broken_row_is_not_locked(self):
        rows = pool()
        rows[5]["kind"] = "easy"
        self.p["pool"].write_text(dump(rows), encoding="utf-8")
        with self.assertRaises(ValueError):
            split.lock("alder", self.root)
        self.assertFalse(self.p["lock"].exists())
        self.assertTrue(self.p["pool"].exists())

    def test_only_the_milestone_1_rows_may_be_marked_m1(self):
        rows = pool()
        rows[10]["by"] = "m1"
        self.p["pool"].write_text(dump(rows), encoding="utf-8")
        with self.assertRaises(ValueError):
            split.lock("alder", self.root)

    def test_a_pool_where_the_vehicle_word_gives_the_answer_away_is_not_locked(self):
        (self.root / "corpus" / "tarn.md").write_text(TARN, encoding="utf-8")
        rows = pool()
        for row in rows:
            if row["gold"]:
                row["gold"] = ["tarn#1"]
                row["text"] += " on the tarn"
        self.p["pool"].write_text(dump(rows), encoding="utf-8")
        with self.assertRaises(ValueError) as caught:
            split.lock("alder", self.root)
        self.assertIn("gives the answer away", str(caught.exception))

    def test_there_are_only_two_splits(self):
        split.lock("alder", self.root)
        with self.assertRaises(ValueError):
            split.load("train", self.root)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run it and watch it fail**

Run: `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_split -v`
Expected: ERROR, `cannot import name 'split' from 'evals'`

- [ ] **Step 3: Write the module**

Create `evals/split.py`:

```python
"""The dev and test split, and the lock that keeps the test rows closed and unchanged.

Run once:  python -m evals.split <word>     (the word is Travis's, given when the pool is final)

The split is by hash, salted with that word, so nobody knows which rows are test rows while
the rows are being written.
"""

import hashlib
import json
import sys
from pathlib import Path

from app import db
from evals import paraphrase, questions

ROOT = Path(__file__).resolve().parent.parent
TEST_QUOTA = {"paraphrase": 40, "direct": 20, "confuser": 20, "unanswerable": 20}
WIDEST_VEHICLE_GAP = 0.15


def _sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _row_hash(row):
    return _sha(json.dumps(row, sort_keys=True, ensure_ascii=False))


def _dump(rows):
    return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)


def paths(root=ROOT):
    evals = Path(root) / "evals"
    return {
        "pool": evals / "pool.jsonl",
        "dev": evals / "questions.dev.jsonl",
        "test": evals / "questions.test.jsonl",
        "lock": evals / "split.lock.json",
        "freeze": evals / "freeze.json",
        "exempt": evals / "exempt.txt",
        "m1": evals / "first_signal.jsonl",
    }


def corpus_digest(corpus_dir):
    """One hash over every corpus file. Chunk ids are positional, so any edit can move an answer."""
    files = sorted(Path(corpus_dir).glob("*.md"))
    return _sha("".join(f"{p.name}:{_file_sha(p)}\n" for p in files))


def assign(rows, salt):
    """Split by salted hash: within each kind, the new rows with the smallest hashes are test.

    A milestone 1 row is always dev. It has been run and read, so it can never be held back.
    """
    if not salt:
        raise ValueError("the split needs a word that was not known while the rows were written")
    rank = lambda row_id: _sha(f"{salt}:{row_id}")
    done = {"dev": [r["id"] for r in rows if r["by"] == "m1"], "test": []}
    for kind, quota in TEST_QUOTA.items():
        fresh = sorted((r["id"] for r in rows if r["kind"] == kind and r["by"] != "m1"), key=rank)
        if len(fresh) < quota:
            raise ValueError(f"{kind}: {len(fresh)} new rows, and the test set needs {quota}")
        done["test"] += fresh[:quota]
        done["dev"] += fresh[quota:]
    if len(done["dev"]) + len(done["test"]) != len(rows):
        raise ValueError("a row has a kind the split does not know")
    return {name: sorted(ids) for name, ids in done.items()}


def lock(salt, root=ROOT):
    """Check the pool, write the two split files and the lock, and remove the pool. Runs once."""
    p, corpus = paths(root), Path(root) / "corpus"
    if p["lock"].exists():
        raise FileExistsError("the split is already locked; a new split is a new test set")
    rows = questions.read(p["pool"])
    chunks = db.read_corpus(corpus)
    questions.check(rows, chunks)
    broken = paraphrase.problems(rows, chunks, paraphrase.read_exempt(p["exempt"]))
    marked = sorted(r["id"] for r in rows if r["by"] == "m1")
    if marked != sorted(r["id"] for r in questions.read(p["m1"])):
        broken.append("the rows marked m1 are not exactly the milestone 1 rows")
    named, absent = questions.vehicle_gap(rows, chunks)
    if abs(named - absent) > WIDEST_VEHICLE_GAP:
        broken.append(
            f"{named:.0%} of answerable rows name a vehicle and {absent:.0%} of on-topic "
            "unanswerable rows do, so the vehicle word gives the answer away"
        )
    if broken:
        raise ValueError("\n".join(broken))
    done = assign(rows, salt)
    by_id = {r["id"]: r for r in rows}
    record = {
        "salt": salt,
        "corpus": corpus_digest(corpus),
        "exempt": _file_sha(p["exempt"]),
        "dev": done["dev"],
        "test": {i: _row_hash(by_id[i]) for i in done["test"]},
    }
    p["dev"].write_text(_dump(by_id[i] for i in done["dev"]), encoding="utf-8")
    p["test"].write_text(_dump(by_id[i] for i in done["test"]), encoding="utf-8")
    p["lock"].write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    p["pool"].unlink()
    return done


def verify(root=ROOT):
    """Raise unless the corpus, the exempt list and both split files are what the lock recorded."""
    p = paths(root)
    record = json.loads(p["lock"].read_text(encoding="utf-8"))
    if corpus_digest(Path(root) / "corpus") != record["corpus"]:
        raise RuntimeError(
            "the corpus changed after the split was locked, so gold ids may point at other passages"
        )
    if _file_sha(p["exempt"]) != record["exempt"]:
        raise RuntimeError("the exempt list changed after the split was locked")
    if sorted(r["id"] for r in questions.read(p["dev"])) != record["dev"]:
        raise RuntimeError("the dev rows are not the rows the lock recorded")
    if {r["id"]: _row_hash(r) for r in questions.read(p["test"])} != record["test"]:
        raise RuntimeError("a test row was added, removed or edited after the split was locked")


def load(name, root=ROOT):
    """The rows of one split, for a run. The test rows stay closed until the freeze names this lock."""
    p = paths(root)
    if name not in ("dev", "test"):
        raise ValueError(f"no split called {name!r}")
    if name == "test":
        freeze = json.loads(p["freeze"].read_text(encoding="utf-8")) if p["freeze"].exists() else {}
        if freeze.get("lock") != _file_sha(p["lock"]):
            raise RuntimeError("the test rows are closed until evals/freeze.json names this lock")
    verify(root)
    return questions.read(p[name])


def structure_rows(root=ROOT):
    """Every row, for structure checks only: the pool before the lock, both split files after.

    Never score these. After the lock they include the test rows.
    """
    p = paths(root)
    if p["pool"].exists():
        return questions.read(p["pool"])
    return questions.read(p["dev"]) + questions.read(p["test"])


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m evals.split <word>")
    result = lock(sys.argv[1])
    print(f"locked: {len(result['dev'])} dev rows, {len(result['test'])} test rows")
    print(f"lock sha256: {_file_sha(paths()['lock'])}")
```

- [ ] **Step 4: Run it**

Run: `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_split -v`
Expected: 18 tests, `OK`

- [ ] **Step 5: Commit**

```bash
git add evals/split.py tests/test_split.py
git commit -m "Split by salted hash, with a lock that keeps the test rows closed and unchanged"
```

---

### Task 6: The blind writer

**Files:**
- Create: `evals/blind.py`, `tests/test_blind.py`
- Create (by running it): `evals/blind_raw.jsonl`

**Interfaces:**
- Consumes: `db.read_corpus`.
- Produces: `blind.outline(chunks) -> str`, `blind.parse(reply) -> list[str]`, `blind.write(chunks, send=blind.post, per_doc=12) -> list[{"doc", "text"}]`, `blind.add_batch(existing, new) -> list`, and `evals/blind_raw.jsonl` with one `{"doc": ..., "text": ..., "batch": n}` per line.

The writer is a local Gemma 4 through LM Studio. It is a different model family from Jev and from Claude, and it sees titles and headings only, so it cannot reuse a passage's wording and it does not share a family with any arm being measured. The prompt below is the whole of what it sees. It is a measurement instrument, so review its wording.

The file only grows. A run adds a batch after the lines already there, and every line must later get a label, so a second run cannot be used to swap weak questions for better ones.

- [ ] **Step 1: Write the failing tests**

Create `tests/test_blind.py`:

```python
import json
import unittest
from pathlib import Path

from app import db
from evals import blind

ROOT = Path(__file__).resolve().parent.parent


class Outline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chunks = db.read_corpus(ROOT / "corpus")
        cls.text = blind.outline(cls.chunks)

    def test_it_shows_every_title_vehicle_and_heading(self):
        for c in self.chunks:
            self.assertIn(f"{c['title']} ({c['vehicle']})", self.text)
            self.assertIn(f"  - {c['section']}", self.text)

    def test_it_shows_no_passage_text(self):
        self.assertGreater(len(self.chunks), 100)  # a check over no chunks would pass
        leaked = [c["id"] for c in self.chunks if c["body"][:60] in self.text]
        self.assertEqual(leaked, [])


class Parse(unittest.TestCase):
    def test_list_marks_blank_lines_and_capitals_are_removed(self):
        reply = "1. How tight is it?\n\n- what size socket\n* Which way does it turn\n"
        self.assertEqual(
            blind.parse(reply), ["how tight is it?", "what size socket", "which way does it turn"]
        )

    def test_an_empty_reply_is_an_error(self):
        with self.assertRaises(ValueError):
            blind.parse("\n  \n")


class Write(unittest.TestCase):
    CHUNKS = [
        {"id": "a#1", "doc": "a", "title": "Job A", "vehicle": "Tarn sedan",
         "section": "Overview", "body": "SECRET BODY ONE"},
        {"id": "a#2", "doc": "a", "title": "Job A", "vehicle": "Tarn sedan",
         "section": "1. Drain", "body": "SECRET BODY TWO"},
        {"id": "b#1", "doc": "b", "title": "Job B", "vehicle": "all vehicles",
         "section": "Lifts", "body": "SECRET BODY THREE"},
    ]

    def test_one_request_per_document_and_no_passage_text_leaves(self):
        sent = []

        def send(body):
            sent.append(body)
            return {"choices": [{"message": {"content": "how long does it take\nwhat do i need"}}]}

        rows = blind.write(self.CHUNKS, send=send)
        self.assertEqual(len(sent), 2)
        self.assertEqual([r["doc"] for r in rows], ["a", "a", "b", "b"])
        self.assertFalse(any("SECRET" in json.dumps(body) for body in sent))
        self.assertIn("Job B (all vehicles)", sent[1]["messages"][0]["content"])


class Batches(unittest.TestCase):
    def test_a_new_batch_goes_after_the_old_lines_and_is_numbered(self):
        first = blind.add_batch([], [{"doc": "a", "text": "q1"}])
        both = blind.add_batch(first, [{"doc": "a", "text": "q2"}])
        self.assertEqual([(r["text"], r["batch"]) for r in both], [("q1", 1), ("q2", 2)])


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run it and watch it fail**

Run: `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_blind -v`
Expected: ERROR, `cannot import name 'blind' from 'evals'`

- [ ] **Step 3: Write the module**

Create `evals/blind.py`:

```python
"""Questions written blind: the writer sees document titles and section headings, never a passage.

Run:  python -m evals.blind      (free: a local model through LM Studio; nothing leaves the machine)

Each run adds one batch to evals/blind_raw.jsonl. Nothing is ever removed from that file.
"""

import json
import re
import urllib.request
from pathlib import Path

from app import db

ROOT = Path(__file__).resolve().parent.parent
URL = "http://localhost:1234/v1/chat/completions"
MODEL = "google/gemma-4-26b-a4b-qat"
PER_DOC = 12
MOST_BATCHES = 3

PROMPT = """You work in a small auto repair shop. Your hands are busy, so you ask questions out loud.

The shop keeps the documents below. You can see only their titles and section headings, not what they say.

{outline}

Write {n} questions a mechanic would ask out loud while doing the work covered by this one document:
{title} ({vehicle})

Rules:
- Ask what you would need to know in the middle of the job: a value, a tool, an order, a risk, a reason.
- Use your own everyday words. Do not copy the headings.
- If the document is for one vehicle, say which vehicle you mean.
- Some of your questions may have no answer in the document. That is fine.
- One question per line, lower case, no numbering, nothing else."""


def outline(chunks):
    """Titles, vehicles and section headings, grouped by document. No passage text."""
    docs = {}
    for c in chunks:
        docs.setdefault(c["doc"], (c["title"], c["vehicle"], []))[2].append(c["section"])
    return "\n".join(
        f"{title} ({vehicle})\n" + "\n".join(f"  - {section}" for section in sections)
        for title, vehicle, sections in docs.values()
    )


def parse(reply):
    """The questions in a reply: one per line, lower case, list marks stripped."""
    lines = (re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", line).strip() for line in reply.splitlines())
    found = [line.lower() for line in lines if line]
    if not found:
        raise ValueError("the writer returned no questions")
    return found


def post(body, url=URL, timeout=300):
    request = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"), headers={"content-type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read())


def write(chunks, send=post, per_doc=PER_DOC):
    """One request per document. Returns rows of {doc, text}."""
    shown = outline(chunks)
    first = {}
    for c in chunks:
        first.setdefault(c["doc"], c)
    rows = []
    for doc, c in first.items():
        prompt = PROMPT.format(outline=shown, n=per_doc, title=c["title"], vehicle=c["vehicle"])
        reply = send(
            {
                "model": MODEL,
                "temperature": 0.8,
                "max_tokens": 1000,
                "reasoning_effort": "none",
                "messages": [{"role": "user", "content": prompt}],
            }
        )
        rows += [{"doc": doc, "text": q} for q in parse(reply["choices"][0]["message"]["content"])]
    return rows


def add_batch(existing, new):
    """`existing` followed by `new`, each new row marked with the next batch number."""
    batch = 1 + max((r["batch"] for r in existing), default=0)
    return existing + [{**r, "batch": batch} for r in new]


def main():
    out = ROOT / "evals" / "blind_raw.jsonl"
    lines = out.read_text(encoding="utf-8").splitlines() if out.exists() else []
    existing = [json.loads(line) for line in lines if line.strip()]
    if max((r["batch"] for r in existing), default=0) >= MOST_BATCHES:
        raise SystemExit(f"{MOST_BATCHES} batches are written already; a shortfall now goes to Travis")
    rows = add_batch(existing, write(db.read_corpus(ROOT / "corpus")))
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    print(f"batch {rows[-1]['batch']}: {len(rows) - len(existing)} questions, {len(rows)} in all")


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run the tests**

Run: `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_blind -v`
Expected: 6 tests, `OK`

- [ ] **Step 5: Run the writer**

The laptop should be on mains power. Gemma 4 26B takes about 16 GB of memory.

```bash
~/.lmstudio/bin/lms load google/gemma-4-26b-a4b-qat -y
.venv/bin/python -m evals.blind
~/.lmstudio/bin/lms unload --all
```

Expected: `batch 1: about 192 questions` (16 documents, 12 each; the model may give a line more or fewer). If a request fails, nothing is written: run it again. Never edit the file by hand.

- [ ] **Step 6: Commit**

```bash
git add evals/blind.py tests/test_blind.py evals/blind_raw.jsonl
git commit -m "Blind writer: questions from titles and headings only, by a local model"
```

---

### Task 7: The question pool

**Files:**
- Create: `evals/pool.jsonl`, `evals/blind_labels.jsonl`, `tests/test_sets.py`

**Interfaces:**
- Consumes: everything from Tasks 3 to 6.
- Produces: `evals/pool.jsonl`, 175 rows: the 25 milestone 1 rows plus 150 new ones (60 paraphrases, 30 direct, 30 confusers, 30 unanswerable).

Who writes what:

| Kind | New rows | Blind, at most | Blind, at least | Author |
|---|---|---|---|---|
| paraphrase | 60 | 60 | 36 | top-ups only |
| direct | 30 | 22 | 15 | 8 whole-job rows, then top-ups |
| unanswerable | 30 | 19 (`detail_absent`) | 12 | 5 `off_topic`, 6 `job_absent`, then top-ups |
| confuser | 30 | 0 | 0 | all 30: a confuser has to be aimed at a twin passage |

- [ ] **Step 1: Write the failing tests for the real data**

Create `tests/test_sets.py`:

```python
import re
import unittest
from collections import Counter
from pathlib import Path

from app import db
from evals import paraphrase, questions, split

ROOT = Path(__file__).resolve().parent.parent
NEW_ROWS = {"paraphrase": 60, "direct": 30, "confuser": 30, "unanswerable": 30}
BLIND_AT_LEAST = {"paraphrase": 36, "direct": 15, "unanswerable": 12}
AT_LEAST = {
    "cross_vehicle": 10,
    "front_rear": 4,
    "same_part_other_job": 5,
    "two_values": 4,
    "cross_reference": 2,
    "synthetic_vs_real": 2,
    "off_topic": 5,
    "job_absent": 6,
    "detail_absent": 12,
}
DROP_REASONS = {"duplicate", "not_a_question", "unclear", "surplus"}
MOST_JUDGED_DROPS = 0.10  # the share of blind lines the author may drop as unclear or not a question
# Words that carry a question's meaning, and words that are both a part and an action. If one
# of these were exempt, the paraphrase rule would pass rows that copy their passage.
NEVER_EXEMPT = (
    "torque tighten tight replace remove check minimum thick much long often first "
    "lift lower bleed left right screw"
)


class QuestionSet(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chunks = db.read_corpus(ROOT / "corpus")
        cls.rows = split.structure_rows(ROOT)
        cls.fresh = [r for r in cls.rows if r["by"] != "m1"]
        cls.exempt = paraphrase.read_exempt(ROOT / "evals" / "exempt.txt")
        cls.raw = [r["text"] for r in questions.read(ROOT / "evals" / "blind_raw.jsonl")]
        cls.labels = questions.read(ROOT / "evals" / "blind_labels.jsonl")

    def test_every_row_is_sound(self):
        self.assertEqual(questions.problems(self.rows, self.chunks), [])

    def test_every_paraphrase_keeps_the_rule(self):
        self.assertEqual(paraphrase.problems(self.rows, self.chunks, self.exempt), [])

    def test_exempt_words_are_names_not_verbs_or_measures(self):
        self.assertEqual(paraphrase.own_terms(NEVER_EXEMPT, self.exempt), NEVER_EXEMPT.split())

    def test_the_set_has_the_planned_shape(self):
        self.assertEqual(dict(Counter(r["kind"] for r in self.fresh)), NEW_ROWS)

    def test_the_rows_marked_m1_are_exactly_the_milestone_1_rows(self):
        old = sorted(r["id"] for r in questions.read(ROOT / "evals" / "first_signal.jsonl"))
        self.assertEqual(sorted(r["id"] for r in self.rows if r["by"] == "m1"), old)

    def test_the_hard_cases_are_there(self):
        subs = Counter(r.get("sub") for r in self.fresh)
        for sub, least in AT_LEAST.items():
            self.assertGreaterEqual(subs[sub], least, sub)
        self.assertGreaterEqual(sum("job" in r for r in self.rows), 8)

    def test_most_new_rows_of_each_kind_were_written_blind(self):
        blind = Counter(r["kind"] for r in self.fresh if r["by"] == "blind")
        for kind, least in BLIND_AT_LEAST.items():
            self.assertGreaterEqual(blind[kind], least, kind)

    def test_a_blind_row_is_the_writers_words_unchanged(self):
        raw = set(self.raw)
        changed = [
            r["id"]
            for r in self.rows
            if r["by"] == "blind"
            and r["text"] not in raw
            and re.sub(r" on the (tarn|larch)$", "", r["text"]) not in raw
        ]
        self.assertEqual(changed, [])

    def test_every_blind_question_has_a_label_and_few_are_dropped_on_judgement(self):
        self.assertEqual(set(self.raw) - {label["text"] for label in self.labels}, set())
        reasons = Counter(label["drop"] for label in self.labels if "drop" in label)
        self.assertLessEqual(set(reasons), DROP_REASONS)
        judged = reasons["unclear"] + reasons["not_a_question"]
        self.assertLessEqual(judged, MOST_JUDGED_DROPS * len(self.raw))

    def test_the_vehicle_word_does_not_give_the_answer_away(self):
        named, absent = questions.vehicle_gap(self.rows, self.chunks)
        self.assertLessEqual(abs(named - absent), split.WIDEST_VEHICLE_GAP)

    def test_the_lock_matches_the_files(self):
        if not split.paths(ROOT)["lock"].exists():
            self.skipTest("the split is not locked yet (Task 8)")
        split.verify(ROOT)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run it and watch it fail**

Run: `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_sets -v`
Expected: ERROR in `setUpClass`, no `evals/pool.jsonl`.

- [ ] **Step 3: Start the pool with the milestone 1 rows**

They keep their ids and become dev rows for good. The changes are mechanical: `by` is `m1`; a confuser or unanswerable row gets its `sub`; a row gets ` on the tarn` if its gold is in a Tarn document or if it is an on-topic unanswerable row; the rear-pads walk-through gets `job`.

```bash
.venv/bin/python - <<'EOF'
import json
from pathlib import Path
from app import db
from evals import questions

chunks = {c["id"]: c for c in db.read_corpus("corpus")}
SUB = {
    "c01": "front_rear", "c02": "front_rear", "c03": "front_rear", "c04": "front_rear",
    "c05": "same_part_other_job",
    "u01": "off_topic", "u02": "job_absent", "u03": "job_absent", "u04": "detail_absent",
    "u05": "job_absent",
}
rows = []
for row in questions.read("evals/first_signal.jsonl"):
    row["by"] = "m1"
    if row["id"] in SUB:
        row["sub"] = SUB[row["id"]]
    on_topic_gap = row.get("sub") in ("job_absent", "detail_absent")
    if on_topic_gap or any(chunks[g]["vehicle"] == "Tarn sedan" for g in row["gold"]):
        row["text"] += " on the tarn"
    if row["id"] == "p09":
        row["job"] = "rear-brake-pads"
    rows.append(row)
Path("evals/pool.jsonl").write_text(
    "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8"
)
print(len(rows), "rows")
EOF
```

Expected: `25 rows`

- [ ] **Step 4: Let the rule relabel the milestone 1 paraphrases**

About seven of the ten milestone 1 paraphrases share plain words with their passage (`hang`, `take`, `use`, `first`, `keep`, `wear`, `old`). A row that breaks the rule becomes `direct`. This is the rule deciding, not the author.

```bash
.venv/bin/python - <<'EOF'
import json
from pathlib import Path
from app import db
from evals import paraphrase, questions

chunks = db.read_corpus("corpus")
exempt = paraphrase.read_exempt("evals/exempt.txt")
rows = questions.read("evals/pool.jsonl")
for row in rows:
    if row["kind"] == "paraphrase" and paraphrase.problems([row], chunks, exempt):
        row["kind"] = "direct"
        print("now direct:", row["id"])
Path("evals/pool.jsonl").write_text(
    "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8"
)
print(questions.problems(rows, chunks))
EOF
```

Expected: a list of relabelled ids, then `[]`. Then add gold where a new document also answers a milestone 1 row. One is known: `p10` (where the old oil goes) is also answered by `shop-waste#1`. Read the other 19 answerable rows against the new shop-wide documents and add any chunk id that answers them.

- [ ] **Step 5: Label every blind question, and commit the labels**

Create `evals/blind_labels.jsonl` with one line for each line of `evals/blind_raw.jsonl`, same text:

```json
{"text": "how tight do the pan bolts go on the larch", "gold": ["oil-change-larch#3"], "type": "step"}
{"text": "what colour is the new filter", "gold": [], "type": "step"}
{"text": "list the steps", "drop": "unclear"}
```

Rules for the label:

- `gold` is every chunk that answers the question, read from the corpus. Look in the writer's document first, then in the shop-wide documents and the real document. A passage for the other vehicle is never gold.
- If the question names no vehicle, label it for the vehicle of the document it was written about; Step 6 adds the words ` on the <vehicle>`. If it names a vehicle, the gold comes from that vehicle's documents, whichever document it was written about.
- No chunk answers it: `gold` is `[]`. It becomes an unanswerable row.
- A whole-job question ("walk me through", "what are the steps"): `type` is `task`, `gold` is the overview chunk, and add `"job": "<document stem>"`.
- `drop` only for: `duplicate` (same question as an earlier line), `not_a_question`, `unclear` (it cannot be labelled at all, for example it mixes two vehicles). A question that is hard, odd, badly worded or open to two readings is not unclear: label the reading a mechanic would most likely mean. At most one line in ten may be dropped as `unclear` or `not_a_question`, and a test holds that.

Commit the labels before anything is built from them, so the record shows they were not adjusted to what they produced:

```bash
git add evals/blind_labels.jsonl
git commit -m "Blind labels, before any row is built from them"
```

- [ ] **Step 6: Turn the labels into rows**

The kind is decided by the rule, and which rows are kept is decided by a hash of the question's text, so the author picks neither. What the author does control is the label itself, which is why it was committed first and why Task 8 has a person check a sample.

```bash
.venv/bin/python - <<'EOF'
import hashlib
import json
import re
from pathlib import Path
from app import db
from evals import paraphrase, questions

BUDGET = {"paraphrase": 60, "direct": 22, "unanswerable": 19}
chunks = db.read_corpus("corpus")
by_id = {c["id"]: c for c in chunks}
word = lambda vehicle: None if vehicle == "all vehicles" else questions.vehicle_word(vehicle)
named = {word(c["vehicle"]) for c in chunks} - {None}
vehicle_of_doc = {c["doc"]: c["vehicle"] for c in chunks}
doc_of = {r["text"]: r["doc"] for r in questions.read("evals/blind_raw.jsonl")}
exempt = paraphrase.read_exempt("evals/exempt.txt")
labels = questions.read("evals/blind_labels.jsonl")
for label in labels:  # safe to run twice: start again from the milestone 1 rows
    if label.get("drop") == "surplus":
        del label["drop"]
pool = [r for r in questions.read("evals/pool.jsonl") if r["by"] == "m1"]
used = dict.fromkeys(BUDGET, 0)
order = sorted(
    (l for l in labels if "drop" not in l),
    key=lambda l: hashlib.sha256(l["text"].encode("utf-8")).hexdigest(),
)
for label in order:
    text, gold = label["text"], label["gold"]
    # An answerable row takes its vehicle from its gold. An unanswerable one takes it from the
    # document it was written about, so both kinds name a vehicle equally often.
    owners = {word(by_id[g]["vehicle"]) for g in gold} if gold else {word(vehicle_of_doc[doc_of[text]])}
    owners -= {None}
    if len(owners) == 1 and not set(re.findall(r"[a-z0-9]+", text)) & named:
        text += f" on the {min(owners)}"
    row = {"id": "", "kind": "paraphrase", "type": label["type"], "text": text, "gold": gold, "by": "blind"}
    if "job" in label:
        row["job"] = label["job"]
    if not gold:
        row.update(kind="unanswerable", sub="detail_absent")
    elif paraphrase.problems([row], chunks, exempt):
        row["kind"] = "direct"
    if used[row["kind"]] == BUDGET[row["kind"]]:
        label["drop"] = "surplus"
        continue
    used[row["kind"]] += 1
    row["id"] = f"q{len(pool) - 24:03}"
    pool.append(row)
dump = lambda rows: "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
Path("evals/pool.jsonl").write_text(dump(pool), encoding="utf-8")
Path("evals/blind_labels.jsonl").write_text(dump(labels), encoding="utf-8")
print("blind rows:", used, "| room left:", {k: BUDGET[k] - v for k, v in used.items()})
print(questions.problems(pool, chunks))
EOF
```

Expected: the counts used, the room left, then `[]`. A problem line here means a label is wrong (most often a gold chunk for the other vehicle): fix the label, commit it, and run this step again. It starts over from the 25 milestone 1 rows each time, so run it only before Step 8.

- [ ] **Step 7: If the writer came up short, add a batch**

The floors are 36 blind paraphrases, 15 blind direct rows and 12 blind unanswerable rows. If Step 6 printed fewer of any, run Task 6 Step 5 again for another batch, label only the new lines (Step 5, with its commit), and run Step 6 again. After the third batch the writer refuses to run: stop and tell Travis which floor was not reached. Do not fill a floor by hand.

- [ ] **Step 8: Write the rest by hand**

Append to `evals/pool.jsonl`, ids continuing from the last `q` number, `by` set to `author`:

- **30 confusers.** At least: 10 `cross_vehicle` (the same job exists for the other vehicle with a different answer), 4 `front_rear`, 5 `same_part_other_job` (the Larch's two drain plugs; the battery terminal nut and the alternator's charge cable nut; lug nuts in two Larch documents), 4 `two_values` (front and rear bleed screws; upper and lower alternator bolts; the two lift capacities; the transmission temperature window), 2 `cross_reference` (the alternator steps that point at the battery document), 2 `synthetic_vs_real` (brake dust and compressed air, where a shop document and the OSHA bulletin both speak). The gold is the passage for the thing asked, never its twin.
- **11 unanswerable rows:** 5 `off_topic` (type `other`, no vehicle) and 6 `job_absent` (a real job the shop has no document for; not a timing belt, spark plugs or tire rotation, which milestone 1 already used). Name a vehicle in the `job_absent` rows as often as the answerable rows do: in four or five of the six.
- **8 whole-job rows**, kind `direct`, type `task`, with `job` set: "what are the steps for the coolant drain and refill on the tarn".
- **Top-ups** for whatever room Step 6 left after the last batch. A paraphrase must pass the rule. A `detail_absent` row asks for something a document's heading suggests and its text does not say.

Every question about a one-vehicle document names the vehicle. Write as a mechanic talks.

- [ ] **Step 9: Run the suite**

Run: `.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -t .`
Expected: `Ran 149 tests`, `OK (skipped=1)`. The one skip is the lock test, which starts running after Task 8.

- [ ] **Step 10: Commit**

```bash
git add evals/pool.jsonl evals/blind_labels.jsonl evals/blind_raw.jsonl tests/test_sets.py
git commit -m "Question pool: 175 rows, most of the new ones written blind"
```

---

### Task 8: The difficulty check, the label check, then the lock

**Files:**
- Create: `evals/m2_check.py`, `tests/test_m2_check.py`
- Create: `evals/label_check.json` (Travis's verdicts)
- Create (by running the lock): `evals/questions.dev.jsonl`, `evals/questions.test.jsonl`, `evals/split.lock.json`

**Interfaces:**
- Consumes: `retrieve.shortlist`, `score.rate`, `split.load`, `split.structure_rows`, `split.paths`, `questions.vehicle_word`, `db.ingest`, `db.read_corpus`.
- Produces: `m2_check.keyword_report(rows, conn, k=12, strip=()) -> (lines, top1_hits, answerable_rows)`, `m2_check.sample_ids(rows, salt, n=20) -> list[str]`, `m2_check.sample(rows, chunks, salt, n=20) -> str`, `m2_check.label_check(rows, path, n=20) -> (agreed, checked) or None`, `m2_check.status(root) -> list[(label, done)]`, and the command `python -m evals.m2_check`.

Three things happen here, in this order, and the order matters.

1. **A free difficulty check on the whole pool.** Milestone 1's weakness was that every arm sat near the top. Its keyword top 1 was 17 of 20 (85%). If the pool is at or above that, it is no harder. The number is scored with the vehicle word taken out of each question: the search index does not hold the vehicle, so ` on the tarn` drags overview passages up the ranking, and that would make the pool look harder for a reason that has nothing to do with the questions.
2. **A person checks 20 labels**, picked by a word he supplies, from the new rows only. This happens before the lock so that a wrong label can still be fixed wherever it would have landed.
3. **The lock**, with a second word.

- [ ] **Step 1: Write the failing tests**

Create `tests/test_m2_check.py`:

```python
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import db
from evals import m2_check

DOC = """---
title: Oil change
vehicle: Tarn sedan
---

## [task] Overview

Tarn sedan.

## [step] Drain

Remove the drain plug and let the oil run into the pan until it only drips, then tighten the drain plug to 30 ft-lb.

## [hazard] Hot oil

Oil can burn skin.
"""
ROWS = [
    {"id": "q1", "kind": "direct", "by": "author",
     "text": "how tight is the pan bolt on the tarn", "gold": ["oil#2"]},
    {"id": "q2", "kind": "paraphrase", "by": "blind", "text": "can oil burn me", "gold": ["oil#2"]},
    {"id": "q3", "kind": "unanswerable", "by": "author", "text": "weather tomorrow", "gold": []},
]
POOL = ROWS + [{"id": "p01", "kind": "direct", "by": "m1", "text": "old row", "gold": ["oil#2"]}]
CHUNKS = [{"id": "oil#2", "title": "Oil change", "section": "Drain", "body": "Tighten the drain plug."}]


class KeywordReport(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        root = Path(self.dir.name)
        (root / "corpus").mkdir()
        (root / "corpus" / "oil.md").write_text(DOC, encoding="utf-8")
        db.ingest(root / "corpus", root / "x.db")
        self.conn = sqlite3.connect(root / "x.db")
        self.addCleanup(self.conn.close)

    def test_it_scores_answerable_rows_only_and_groups_them(self):
        # As asked, "tarn" pulls the overview above the right passage for q1, and q2's passage
        # ranks third. Both are in the shortlist; neither is first.
        lines, top, rows = m2_check.keyword_report(ROWS, self.conn)
        self.assertEqual((top, rows), (0, 2))
        self.assertIn("recall at 12 2/2", lines[0])
        self.assertIn("top 1 0/2", lines[0])
        self.assertEqual(
            [line[:20].strip() for line in lines],
            ["all", "kind direct", "by author", "kind paraphrase", "by blind"],
        )

    def test_vehicle_words_can_be_taken_out_before_the_search(self):
        _, top, rows = m2_check.keyword_report(ROWS, self.conn, strip={"tarn"})
        self.assertEqual((top, rows), (1, 2))

    def test_no_answerable_rows_is_an_error(self):
        with self.assertRaises(ValueError):
            m2_check.keyword_report(ROWS[2:], self.conn)


class LabelSample(unittest.TestCase):
    def test_the_sample_is_new_answerable_rows_only(self):
        self.assertEqual(m2_check.sample_ids(POOL, "alder", 5), ["q1", "q2"])

    def test_it_prints_each_picked_row_with_its_gold_passage(self):
        text = m2_check.sample(POOL, CHUNKS, "alder", 2)
        self.assertEqual(text.count("-> oil#2"), 2)
        self.assertIn("Tighten the drain plug.", text)
        self.assertNotIn("weather", text)
        self.assertNotIn("old row", text)

    def test_a_saved_check_counts_only_if_it_is_the_picked_sample(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "label_check.json"
            self.assertIsNone(m2_check.label_check(POOL, path, 2))
            path.write_text(json.dumps({"salt": "alder", "rows": {"q1": True, "q2": False}}))
            self.assertEqual(m2_check.label_check(POOL, path, 2), (1, 2))
            path.write_text(json.dumps({"salt": "alder", "rows": {"q1": True}}))
            self.assertIsNone(m2_check.label_check(POOL, path, 2))


class Status(unittest.TestCase):
    def test_an_empty_project_has_everything_left_to_do(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "evals").mkdir()
            self.assertEqual([done for _, done in m2_check.status(d)], [False] * 4)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run it and watch it fail**

Run: `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_m2_check -v`
Expected: ERROR, `cannot import name 'm2_check' from 'evals'`

- [ ] **Step 3: Write the module**

Create `evals/m2_check.py`:

```python
"""Where milestone 2 stands, and how hard the questions are for keyword search alone.

Run:  python -m evals.m2_check                  (free: no model is called)
      python -m evals.m2_check --sample <word>  (20 new rows with their gold passages, for a person)

Before the split is locked it scores the whole pool. After, it scores the dev rows only.
"""

import hashlib
import json
import re
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from app import db, retrieve
from evals import questions, score, split

ROOT = Path(__file__).resolve().parent.parent
K = 12
EASY = 0.85  # milestone 1: keyword top 1 was 17 of 20, on questions that named no vehicle
SAMPLE = 20


def keyword_report(rows, conn, k=K, strip=()):
    """Recall at k and top 1 for the answerable rows, overall and by kind and by writer.

    `strip` is a set of words taken out of each question before the search.
    Returns (lines, top 1 hits, answerable rows).
    """
    answerable = [r for r in rows if r["gold"]]
    if not answerable:
        raise ValueError("no answerable rows, so there is nothing to score")
    marks = {}
    for r in answerable:
        text = " ".join(w for w in re.findall(r"[a-z0-9]+", r["text"]) if w not in strip)
        ids = [c["id"] for c in retrieve.shortlist(conn, text, k)]
        marks[r["id"]] = (bool(set(ids) & set(r["gold"])), bool(ids) and ids[0] in r["gold"])
    groups = {"all": answerable}
    for r in answerable:
        groups.setdefault(f"kind {r['kind']}", []).append(r)
        groups.setdefault(f"by {r['by']}", []).append(r)
    lines = [
        f"{name:<20}recall at {k} {score.rate(sum(marks[r['id']][0] for r in group), len(group))}"
        f" | top 1 {score.rate(sum(marks[r['id']][1] for r in group), len(group))}"
        for name, group in groups.items()
    ]
    return lines, sum(top for _, top in marks.values()), len(answerable)


def sample_ids(rows, salt, n=SAMPLE):
    """The ids of `n` new answerable rows, picked by salted hash so the choice is nobody's."""
    rank = lambda row_id: hashlib.sha256(f"{salt}:{row_id}".encode("utf-8")).hexdigest()
    fresh = [r["id"] for r in rows if r["gold"] and r["by"] != "m1"]
    return sorted(sorted(fresh, key=rank)[:n])


def sample(rows, chunks, salt, n=SAMPLE):
    """The picked rows, each with its gold passages, for a person to read."""
    by_id = {c["id"]: c for c in chunks}
    picked = set(sample_ids(rows, salt, n))
    return "\n\n".join(
        f"{r['id']}  {r['text']}\n"
        + "\n".join(
            f"  -> {g}: {by_id[g]['title']} | {by_id[g]['section']}\n     {by_id[g]['body']}"
            for g in r["gold"]
        )
        for r in rows
        if r["id"] in picked
    )


def label_check(rows, path, n=SAMPLE):
    """(agreed, checked) from the saved verdicts, or None if they are not the picked sample."""
    if not Path(path).exists():
        return None
    saved = json.loads(Path(path).read_text(encoding="utf-8"))
    verdicts = saved.get("rows", {})
    picked = bool(saved.get("salt")) and sorted(verdicts) == sample_ids(rows, saved["salt"], n)
    if not picked or not all(type(v) is bool for v in verdicts.values()):
        return None
    return sum(verdicts.values()), len(verdicts)


def status(root=ROOT):
    """(label, done) for each thing milestone 2 still needs from a command or a person."""
    evals, p = Path(root) / "evals", split.paths(root)
    read = lambda path: questions.read(path) if path.exists() else []
    rows = split.structure_rows(root) if p["pool"].exists() or p["dev"].exists() else []
    labels = label_check(rows, evals / "label_check.json")
    checked = sum(bool(a.get("checked_by")) for a in read(evals / "anchor.jsonl"))
    spoken = read(evals / "spoken" / "manifest.jsonl")
    recorded = sum((evals / "spoken" / s["file"]).exists() for s in spoken)
    return [
        (f"gold labels checked by a person: {score.rate(*labels) if labels else 'not yet'}", bool(labels)),
        ("split locked", p["lock"].exists()),
        (f"anchor answers checked against the PDF by a person: {checked} of 8", checked == 8),
        (f"spoken questions recorded: {recorded} of 10", recorded == 10),
    ]


def main(args):
    (ROOT / "data").mkdir(exist_ok=True)
    path = ROOT / "data" / "m2.db"
    counts = db.ingest(ROOT / "corpus", path)
    chunks = db.read_corpus(ROOT / "corpus")
    locked = split.paths()["lock"].exists()
    if args[:1] == ["--sample"]:
        if locked or len(args) != 2:
            sys.exit("usage, before the lock only: python -m evals.m2_check --sample <word>")
        print(sample(split.structure_rows(), chunks, args[1]))
        return 0
    rows = split.load("dev") if locked else split.structure_rows()
    vehicles = {
        questions.vehicle_word(c["vehicle"])
        for c in chunks
        if c["vehicle"] not in ("", questions.SHARED)
    }
    print(f"corpus: {sum(counts.values())} chunks")
    with closing(sqlite3.connect(path)) as conn:
        bare, top, answerable = keyword_report(rows, conn, strip=vehicles)
        asked, _, _ = keyword_report(rows, conn)
    where = "the dev rows" if locked else "the whole pool, before the lock"
    print(f"keyword search alone on {where}, vehicle word taken out of the question:")
    print("\n".join(f"  {line}" for line in bare))
    print("the same with the question as asked (the index does not hold the vehicle):")
    print("\n".join(f"  {line}" for line in asked))
    easy = not locked and top / answerable >= EASY
    if easy:
        print(f"top 1 is {top}/{answerable} with the vehicle word out: no harder than milestone 1 (17/20).")
    todo = status()
    for label, done in todo:
        print(f"[{'x' if done else ' '}] {label}")
    return 1 if easy or not all(done for _, done in todo) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
```

- [ ] **Step 4: Run the tests**

Run: `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_m2_check -v`
Expected: 7 tests, `OK`

- [ ] **Step 5: Run the check on the whole pool**

Run: `.venv/bin/python -m evals.m2_check`
Expected: `corpus: 131 chunks`, two tables, and four unticked boxes. Keep both tables for the commit message of Step 9; this is the only time the whole set is scored.

If it prints `no harder than milestone 1`: stop before the lock and give Travis the tables. The choices are his: lock as it is and say so in the write-up, or add rows first. Nothing is reworded either way: tuning rows until keyword search fails would bias the set against the pipeline.

- [ ] **Step 6: Commit the tool**

```bash
git add evals/m2_check.py tests/test_m2_check.py
git commit -m "A free check: keyword difficulty of the pool, and a hash-picked label sample"
```

- [ ] **Step 7 (Travis): check 20 labels**

Give any word. It picks the rows, so it should not be one the author could have guessed.

Run: `.venv/bin/python -m evals.m2_check --sample <word>`

For each of the 20 rows, read the question and the passages under it. A row is wrong if a passage does not answer the question, or if you can see from the question that another passage should be there. Tell the author which rows are wrong.

The author then writes `evals/label_check.json` with your verdicts as you gave them, before any fix, and fixes the wrong labels in `evals/pool.jsonl`:

```json
{"salt": "<word>", "by": "Travis", "date": "2026-10-10", "rows": {"q003": true, "q017": false}}
```

Read the diff and make this commit yourself, so the record of your check is yours:

```bash
git add evals/label_check.json evals/pool.jsonl
git commit -m "Label check: 20 hash-picked rows read against their passages"
```

The share that agreed goes in the write-up with its interval. With 20 rows, 19 of 20 means the true rate is plausibly anywhere from 76% to 99%, so it can show the labels are not badly wrong and cannot show they are good.

- [ ] **Step 8 (Travis): give a second word, and lock**

A different word from Step 7. It decides which 100 rows are held back.

Run: `.venv/bin/python -m evals.split <second word>`
Expected: `locked: 75 dev rows, 100 test rows`, then `lock sha256: <64 hex digits>`.

From here `evals/questions.test.jsonl`, `evals/blind_raw.jsonl` and `evals/blind_labels.jsonl` are closed files.

- [ ] **Step 9: Run the suite and the check, and commit**

Run: `.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -t .`
Expected: `Ran 156 tests`, `OK` with no skips.

Run: `.venv/bin/python -m evals.m2_check`
Expected: the tables for the dev rows only, with the first two boxes ticked.

```bash
git add -A evals/     # also stages the removal of evals/pool.jsonl
git commit -m "Lock the split: 75 dev rows, 100 test rows held back until the freeze" \
  -m "lock sha256: <from Step 8>" -m "<both pool tables from Step 5>"
```

---

### Task 9: The anchor set

**Files:**
- Modify: `evals/anchor.py`, `tests/test_anchor.py`, `tests/test_sets.py`
- Create: `evals/anchor.jsonl`

**Interfaces:**
- Consumes: `anchor.squash`, `anchor.body_text`, `anchor.OMITTED`, `anchor.DOC`.
- Produces: `anchor.problems(rows, chunks, source, omitted=OMITTED) -> list[str]`, and `evals/anchor.jsonl`.

The anchor is the only fact in the whole measurement that was established outside the pipeline: eight answers a person can check against a government PDF. It is not tuned on. At milestone 5 a pipeline that gets these wrong is wrong, whatever its other numbers say.

- [ ] **Step 1: Write the failing tests**

Add to `tests/test_anchor.py`:

```python
CHUNKS = [{"id": "osha-brake-clutch-asbestos#5", "doc": "osha-brake-clutch-asbestos",
           "body": "8. Dry brushing is prohibited."}]
PAGE = "8. Dry brushing is pro-\nhibited.\n"


def row(**changes):
    base = {"id": "a03", "text": "can i dry brush the brake parts",
            "gold": ["osha-brake-clutch-asbestos#5"], "answer": "prohibited",
            "quote": "Dry brushing is prohibited.", "page": 3}
    return {**base, **changes}


class Problems(unittest.TestCase):
    def test_a_sound_row_has_none(self):
        self.assertEqual(anchor.problems([row()], CHUNKS, PAGE, omitted=()), [])

    def test_each_error_is_named(self):
        cases = [
            ({"quote": "Dry brushing is allowed."}, "not in the source"),
            ({"answer": "allowed"}, "not in the quote"),
            ({"gold": ["shop-safety#1"]}, "gold"),
            ({"gold": []}, "gold"),
            ({"page": 9}, "page"),
            ({"checked_by": "Travis"}, "go together"),
        ]
        for changes, expected in cases:
            with self.subTest(changes=changes):
                found = anchor.problems([row(**changes)], CHUNKS, PAGE, omitted=())
                self.assertTrue(any(expected in line for line in found), found)

    def test_a_missing_field_is_named(self):
        broken = row()
        del broken["quote"]
        self.assertIn("quote", anchor.problems([broken], CHUNKS, PAGE, omitted=())[0])
```

- [ ] **Step 2: Run it and watch it fail**

Run: `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_anchor -v`
Expected: ERROR, `module 'evals.anchor' has no attribute 'problems'`

- [ ] **Step 3: Add the checker**

Append to `evals/anchor.py`:

```python
FIELDS = ("id", "text", "gold", "answer", "quote", "page")


def problems(rows, chunks, source, omitted=OMITTED):
    """Every way an anchor row fails to be checkable against the source."""
    bodies = {c["id"]: squash(c["body"]) for c in chunks if c["doc"] == DOC}
    whole = squash(body_text(source, omitted))
    found = []
    for row in rows:
        name = row.get("id", "?")
        absent = [f for f in FIELDS if f not in row]
        if absent:
            found.append(f"{name}: missing fields {absent}")
            continue
        quote = squash(row["quote"])
        if not row["gold"] or any(g not in bodies for g in row["gold"]):
            found.append(f"{name}: gold must name chunks of the real document")
        elif not any(quote in bodies[g] for g in row["gold"]):
            found.append(f"{name}: the quote is not in a gold chunk")
        if quote not in whole:
            found.append(f"{name}: the quote is not in the source word for word")
        if squash(row["answer"]).lower() not in quote.lower():
            found.append(f"{name}: the answer is not in the quote")
        if row["page"] not in range(1, 6):
            found.append(f"{name}: page must be 1 to 5")
        if bool(row.get("checked_by")) != bool(row.get("checked")):
            found.append(f"{name}: checked_by and checked go together")
    return found
```

- [ ] **Step 4: Run it**

Run: `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_anchor -v`
Expected: 7 tests, `OK`

- [ ] **Step 5: Write the failing test for the real rows**

Add to `tests/test_sets.py` (and `from evals import anchor` to its imports):

```python
class AnchorSet(unittest.TestCase):
    def test_all_eight_rows_can_be_checked_against_the_source(self):
        rows = questions.read(ROOT / "evals" / "anchor.jsonl")
        source = (ROOT / "corpus" / "sources" / "osha-shib-072606.txt").read_text(encoding="utf-8")
        self.assertEqual(len(rows), 8)
        self.assertEqual(anchor.problems(rows, db.read_corpus(ROOT / "corpus"), source), [])
```

Run: `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_sets -v`
Expected: ERROR, no `evals/anchor.jsonl`.

- [ ] **Step 6: Write the eight rows**

Create `evals/anchor.jsonl`. The gold ids assume the nine sections of Task 2 in order. All eight quotes were checked against the extracted text on 2026-10-09.

```json
{"id": "a01", "text": "how many brake jobs a week can a shop do and still use the wet method", "gold": ["osha-brake-clutch-asbestos#6"], "answer": "five", "quote": "in facilities in which five (5) or fewer brake “jobs” (five brake “jobs” are equivalent to five vehicles) or 5 clutches, or some combination totaling 5, are inspected, disassembled, reassembled and/or repaired per week", "page": 3}
{"id": "a02", "text": "what is the legal limit for asbestos in the air", "gold": ["osha-brake-clutch-asbestos#3"], "answer": "0.1 fiber per cubic centimeter", "quote": "the permissible exposure level of 0.1 fiber per cubic centimeter of air, expressed as an 8-hour time-weighted average", "page": 2}
{"id": "a03", "text": "can i dry brush the brake parts", "gold": ["osha-brake-clutch-asbestos#5"], "answer": "prohibited", "quote": "Dry brushing is prohibited.", "page": 3}
{"id": "a04", "text": "what does the label on the asbestos waste container have to say", "gold": ["osha-brake-clutch-asbestos#4"], "answer": "DANGER, CONTAINS ASBESTOS FIBERS", "quote": "“DANGER, CONTAINS ASBESTOS FIBERS, AVOID CREATING DUST, CANCER AND LUNG DISEASE HAZARD.”", "page": 2}
{"id": "a05", "text": "what exposure does an equivalent method have to stay under", "gold": ["osha-brake-clutch-asbestos#7"], "answer": "0.016 f/cc", "quote": "employee exposures must not exceed 0.016 f/cc, as measured by the OSHA reference method and averaged over at least 18 personal samples", "page": 4}
{"id": "a06", "text": "do i need a respirator to change the vacuum filter", "gold": ["osha-brake-clutch-asbestos#4"], "answer": "NIOSH-approved respirator", "quote": "Mechanics should wear an appropriate NIOSH-approved respirator for asbestos when changing vacuum unit filters.", "page": 3}
{"id": "a07", "text": "how do i tell asbestos brake shoes from the other kind", "gold": ["osha-brake-clutch-asbestos#8"], "answer": "cannot be readily distinguished", "quote": "Worn nonasbestos-type brake shoes cannot be readily distinguished from asbestos-type shoes.", "page": 4}
{"id": "a08", "text": "which two methods does osha prefer for brake dust", "gold": ["osha-brake-clutch-asbestos#3"], "answer": "(1) a negative pressure enclosure/HEPA (high-efficiency particulate air) vacuum system, and (2) the low pressure/wet cleaning method", "quote": "The two preferred OSHA methods to control asbestos dust during brake and clutch repair and service are: (1) a negative pressure enclosure/HEPA (high-efficiency particulate air) vacuum system, and (2) the low pressure/wet cleaning method.", "page": 2}
```

- [ ] **Step 7: Run the suite**

Run: `.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -t .`
Expected: `Ran 160 tests`, `OK`

- [ ] **Step 8: Commit**

```bash
git add evals/anchor.py evals/anchor.jsonl tests/test_anchor.py tests/test_sets.py
git commit -m "Anchor set: eight answers a person can check against the OSHA bulletin"
```

- [ ] **Step 9 (Travis): check each answer against the PDF, and commit it yourself**

Open `corpus/sources/osha-shib-072606.pdf`. For each of the eight rows in `evals/anchor.jsonl`: go to the row's `page`, find the `quote`, and confirm that `answer` is what the bulletin says in reply to `text`. For a row that holds, add `"checked_by": "Travis", "checked": "<date>"`. For one that does not, say so: it is rewritten or dropped, and a rewritten row is checked again from the start.

This check is the point of the set. The author and the tests only know the quote is in the text, not that it answers the question.

```bash
git add evals/anchor.jsonl
git commit -m "Anchor answers checked against the PDF"
```

---

### Task 10: Spoken questions

**Files:**
- Create: `evals/spoken/TITLES.md`, `evals/spoken/manifest.jsonl`
- Create (not tracked by git): `evals/spoken/s01.wav` to `s10.wav`

**Interfaces:**
- Produces: `evals/spoken/manifest.jsonl`, one `{"id": "s01", "file": "s01.wav", "text": "..."}` per recording. Milestone 6 transcribes the files and counts how many part names and numbers survive.

- [ ] **Step 1: Write the title sheet**

```bash
mkdir -p evals/spoken
.venv/bin/python - <<'EOF' > evals/spoken/TITLES.md
from app import db
seen = dict.fromkeys((c["title"], c["vehicle"]) for c in db.read_corpus("corpus"))
print("# The shop's documents\n\nRead only this page before recording. Do not open the documents.\n")
print("\n".join(f"- {title} ({vehicle})" for title, vehicle in seen))
EOF
cat evals/spoken/TITLES.md
```

Expected: 16 titles.

- [ ] **Step 2 (Travis): record ten questions**

Read `evals/spoken/TITLES.md` and nothing else from the corpus. Think of ten things a mechanic would ask aloud; make at least six of them carry a number or a part name in the question ("is it the 18 or the 21 millimetre socket for the larch caliper"). Find the microphone's number, then record each one at the pace and distance you would use with greasy hands:

```bash
ffmpeg -f avfoundation -list_devices true -i ""        # note the number beside your microphone
ffmpeg -f avfoundation -i ":0" -ac 1 -ar 16000 -t 15 evals/spoken/s01.wav   # change :0 to that number; press q to stop early
```

Any recorder works if this is awkward: save or convert to `s01.wav` through `s10.wav` in `evals/spoken/`. The audio is ignored by git and never leaves the laptop.

- [ ] **Step 3 (Travis): write down what you said**

Create `evals/spoken/manifest.jsonl`, one line per recording, the words as spoken, lower case:

```json
{"id": "s01", "file": "s01.wav", "text": "is it the eighteen or the twenty one millimetre socket for the larch caliper"}
```

- [ ] **Step 4: Check and commit**

Run: `.venv/bin/python -m evals.m2_check`
Expected: `[x] spoken questions recorded: 10 of 10`

```bash
git add evals/spoken/TITLES.md evals/spoken/manifest.jsonl
git commit -m "Spoken set: ten recorded questions and the words that were said"
```

---

### Task 11: Write it down

**Files:**
- Modify: `README.md`, `CLAUDE.md`

- [ ] **Step 1: Run the exit check**

Run: `.venv/bin/python -m evals.m2_check; echo "exit $?"`
Expected: four ticked boxes and `exit 0`. Anything unticked is still owed; say which in the README and do not call the milestone done.

- [ ] **Step 2: Update `README.md`**

- Status line and roadmap table: milestone 2 done, with the date.
- "What exists today": the new modules and data files, from the File structure table above.
- "Next: milestone 2" becomes "Milestone 2: what was built", with the numbers from the pool check (Task 8 Step 5): corpus size, rows by kind and by writer, keyword recall and top 1 for the pool with the vehicle word out and as asked. Label them as keyword search alone, not as a pipeline result. Give the lock's sha256.
- A new "Next: milestone 3" section. Its first three jobs: (a) count a cut-off baseline answer as a miss and save its text, and record Claude's token usage; (b) put the vehicle where search and Jev can see it, since both read `title | section | body` and two vehicles share titles; (c) score whole-job rows by steps using `job`. Say that dev has 50 new rows and 25 milestone 1 rows, and that the milestone 1 rows are reported apart because they were already used to choose between arms.
- Data formats: the question row (Task 3's table), the anchor row, the lock file, the closed files.
- Known limitations: one model family wrote the corpus and the confusers and labelled every row; the blind rows are a different family but their labels are not; label agreement on the 20-row sample with its interval; the vehicle is named in every question about a one-vehicle document because nothing else knows which car is in the bay; the exempt list is kept by hand, where the design said it would be built from headings; the guards catch mistakes and not a determined author; planted bad answers moved to milestone 4.
- Tests: the new count, pasted from a real run.
- The milestone 1 command now runs its 25 rows against the larger corpus, so it no longer reproduces the saved milestone 1 numbers. The saved rows in `docs/results/` still do.

- [ ] **Step 3: Update `CLAUDE.md`**

State: milestone 2 done on its date; milestone 3 is next. Add to "Rules that are easy to break":

```markdown
- **The corpus and the exempt list are locked.** `evals/split.lock.json` holds their hashes, and every run checks them. Changing either means a new split and a new test set, which is Travis's call.
- **The test rows are closed until the freeze.** Never open, print or grep `evals/questions.test.jsonl`, `evals/blind_raw.jsonl` or `evals/blind_labels.jsonl`. Get rows only through `split.load`, which refuses `test` until `evals/freeze.json` names the lock. `split.structure_rows` is for structure tests and is never scored.
- **A blind row's text is never edited.** If one is wrong, fix its gold (dev rows only) or leave it.
```

- [ ] **Step 4: Run the suite and commit**

Run: `.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -t .`
Expected: `OK`

```bash
git add README.md CLAUDE.md
git commit -m "Milestone 2 written up: what was built, what it cannot say, and what milestone 3 opens with"
```

---

## Not in this milestone

- **Planted bad answers.** First task of milestone 4, written before the verifier.
- **Any paid run.** Jev and Claude are next called at milestone 3, on dev rows only.
- **The vehicle in the search index and in Jev's passage text.** A known gap, left open on purpose so milestone 3 measures it on dev before fixing it.
- **A question that names no vehicle.** Every question about a one-vehicle document names its vehicle. What the product should do when a worker does not is a design question for the team, not a row in this set.
- **Scoring whole-job questions by steps.** The `job` field is recorded now; the scoring is milestone 3.
- **The freeze.** `load("test")` already demands a freeze file that names the lock. What else that file records (prompt and config hashes, the anchor file's hash) is milestone 5.
- **The spoken rows as a human-written question set.** They are scored for transcription only, as the design says. Labelling them with gold would give ten rows no model wrote; worth doing at milestone 3 if Travis wants it.

## Exit checklist

- [ ] 131 chunks in 16 documents; the five milestone 1 files unchanged
- [ ] The real document equals its source word for word, in full and in order
- [ ] 175 rows: 75 dev (50 new), 100 test (40 paraphrases, 20 direct, 20 confusers, 20 unanswerable), locked with a word the author did not hold
- [ ] At least 36 paraphrases, 15 direct rows and 12 unanswerable rows written blind
- [ ] Keyword difficulty for the whole pool recorded once, before the lock, with the vehicle word out
- [ ] Travis: gold labels on 20 hash-picked rows checked, agreement recorded with its interval
- [ ] Travis: 8 anchor answers checked against the PDF
- [ ] Travis: 10 spoken questions recorded
- [ ] Suite passes with warnings as errors; README and CLAUDE.md updated
