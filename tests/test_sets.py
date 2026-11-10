import os
import re
import unittest
from collections import Counter
from pathlib import Path

from app import db
from evals import anchor, paraphrase, questions, split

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
MOST_JUDGED_DROPS = (
    0.10  # the share of blind lines the author may drop as unclear or not a question
)
# Words that carry a question's meaning, and words that are both a part and an action. If one
# of these were exempt, the paraphrase rule would pass rows that copy their passage.
NEVER_EXEMPT = (
    "torque tighten tight replace remove check minimum thick much long often first "
    "lift lower bleed left right screw"
)


@unittest.skipUnless(
    os.environ.get("SHOPTALK_CUSTODIAN") == "1",
    "pool-reading structure checks run by the split custodian only",
)
class QuestionSet(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chunks = db.read_corpus(ROOT / "corpus")
        cls.rows = split.structure_rows(ROOT)
        cls.fresh = [r for r in cls.rows if r["by"] != "m1"]
        cls.exempt = paraphrase.read_exempt(ROOT / "evals" / "exempt.txt")
        cls.raw = [
            r["text"] for r in questions.read(ROOT / "evals" / "blind_raw.jsonl")
        ]
        cls.labels = questions.read(ROOT / "evals" / "blind_labels.jsonl")

    def test_every_row_is_sound(self):
        self.assertEqual(questions.problems(self.rows, self.chunks), [])

    def test_every_paraphrase_keeps_the_rule(self):
        self.assertEqual(paraphrase.problems(self.rows, self.chunks, self.exempt), [])

    def test_exempt_words_are_names_not_verbs_or_measures(self):
        self.assertEqual(
            paraphrase.own_terms(NEVER_EXEMPT, self.exempt), NEVER_EXEMPT.split()
        )

    def test_the_set_has_the_planned_shape(self):
        self.assertEqual(dict(Counter(r["kind"] for r in self.fresh)), NEW_ROWS)

    def test_the_rows_marked_m1_are_exactly_the_milestone_1_rows(self):
        old = sorted(
            r["id"] for r in questions.read(ROOT / "evals" / "first_signal.jsonl")
        )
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
        self.assertEqual(
            set(self.raw) - {label["text"] for label in self.labels}, set()
        )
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


class AnchorSet(unittest.TestCase):
    def test_all_eight_rows_can_be_checked_against_the_source(self):
        rows = questions.read(ROOT / "evals" / "anchor.jsonl")
        source = (ROOT / "corpus" / "sources" / "osha-shib-072606.txt").read_text(
            encoding="utf-8"
        )
        self.assertEqual(len(rows), 8)
        self.assertEqual(
            anchor.problems(rows, db.read_corpus(ROOT / "corpus"), source), []
        )


if __name__ == "__main__":
    unittest.main()
