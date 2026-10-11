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
        self.assertEqual(
            questions.problems([row(type="task", job="battery")], CHUNKS), []
        )

    def test_a_question_about_one_vehicles_document_must_name_that_vehicle(self):
        found = questions.problems([row(text="what is the battery torque")], CHUNKS)
        self.assertIn("tarn", found[0])

    def test_naming_the_other_vehicle_is_an_error(self):
        wrong = row(text="front pad torque on the larch", gold=["front#1"])
        self.assertTrue(questions.problems([wrong], CHUNKS))

    def test_gold_cannot_span_two_vehicles(self):
        both = row(
            text="front pad torque on the tarn", gold=["front#1", "front-larch#1"]
        )
        self.assertTrue(questions.problems([both], CHUNKS))

    def test_a_question_names_at_most_one_vehicle(self):
        found = questions.problems([row(text="is the tarn like the larch")], CHUNKS)
        self.assertIn("more than one vehicle", found[0])

    def test_gold_may_add_a_shop_wide_passage(self):
        self.assertEqual(
            questions.problems([row(gold=["battery#1", "safety#1"])], CHUNKS), []
        )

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
            row(
                id="q3",
                kind="unanswerable",
                sub="job_absent",
                gold=[],
                text="how do i change the clutch on the tarn",
            ),
            row(
                id="q4",
                kind="unanswerable",
                sub="off_topic",
                gold=[],
                text="what is for lunch",
            ),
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
