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
    {
        "id": "q1",
        "kind": "direct",
        "by": "author",
        "text": "how tight is the pan bolt on the tarn",
        "gold": ["oil#2"],
    },
    {
        "id": "q2",
        "kind": "paraphrase",
        "by": "blind",
        "text": "can oil burn me",
        "gold": ["oil#2"],
    },
    {
        "id": "q3",
        "kind": "unanswerable",
        "by": "author",
        "text": "weather tomorrow",
        "gold": [],
    },
]
POOL = ROWS + [
    {"id": "p01", "kind": "direct", "by": "m1", "text": "old row", "gold": ["oil#2"]}
]
CHUNKS = [
    {
        "id": "oil#2",
        "title": "Oil change",
        "section": "Drain",
        "body": "Tighten the drain plug.",
    }
]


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
            path.write_text(
                json.dumps({"salt": "alder", "rows": {"q1": True, "q2": False}})
            )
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
