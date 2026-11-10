import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import db, retrieve

ROOT = Path(__file__).resolve().parent.parent


class Terms(unittest.TestCase):
    def test_question_words_and_fillers_are_dropped(self):
        self.assertEqual(
            retrieve.terms("What is the torque on the caliper bolts?"),
            ["torque", "caliper", "bolts"],
        )

    def test_punctuation_that_breaks_a_search_query_never_reaches_it(self):
        self.assertEqual(
            retrieve.terms("what's the lock-out rule for 5W-30?"),
            ["lock", "out", "rule", "5w", "30"],
        )

    def test_a_misheard_word_brings_the_word_that_was_meant(self):
        self.assertEqual(
            retrieve.terms("break caliber torque"),
            ["break", "brake", "caliber", "caliper", "torque"],
        )

    def test_the_plural_mishearing_is_covered_too(self):
        self.assertEqual(retrieve.terms("front breaks"), ["front", "breaks", "brakes"])

    def test_oil_grade_said_as_one_word_matches_the_hyphenated_form(self):
        self.assertEqual(retrieve.terms("5w30 oil"), ["5w30", "5w", "30", "oil"])


class BuildQuery(unittest.TestCase):
    def test_terms_are_quoted_and_joined_with_or(self):
        self.assertEqual(
            retrieve.build_query("the caliper bolts"), '"caliper" OR "bolts"'
        )

    def test_a_question_with_no_content_word_has_no_query(self):
        self.assertIsNone(retrieve.build_query("what is it and where do I do that?"))


class Shortlist(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.dir.cleanup)
        path = Path(cls.dir.name) / "app.db"
        db.ingest(ROOT / "corpus", path)
        cls.conn = sqlite3.connect(path)
        cls.addClassCleanup(cls.conn.close)

    def test_awkward_transcript_text_searches_without_an_error(self):
        for question in (
            "what's the torque?",
            "lock-out",
            "5W-30 or 5w30?",
            'say "caliper" (front)',
            "bolts AND NOT nuts",
            "*",
            "NEAR(a b)",
        ):
            retrieve.shortlist(self.conn, question)  # must not raise

    def test_the_gold_chunk_is_in_the_shortlist_for_a_plain_question(self):
        ids = [
            c["id"]
            for c in retrieve.shortlist(self.conn, "what is the drain plug torque")
        ]
        self.assertIn("oil-change#3", ids)

    def test_the_shortlist_is_capped(self):
        self.assertLessEqual(
            len(
                retrieve.shortlist(
                    self.conn, "torque bolts brake oil battery wheel", k=12
                )
            ),
            12,
        )
        self.assertEqual(
            len(
                retrieve.shortlist(
                    self.conn, "torque bolts brake oil battery wheel", k=3
                )
            ),
            3,
        )

    def test_best_match_comes_first(self):
        first = retrieve.shortlist(self.conn, "crush washer")[0]
        self.assertEqual(first["doc"], "oil-change")

    def test_a_question_sharing_no_content_word_with_the_corpus_gets_nothing(self):
        self.assertEqual(
            retrieve.shortlist(self.conn, "what is the weather going to be tomorrow"),
            [],
        )
        self.assertEqual(retrieve.shortlist(self.conn, "what is it?"), [])

    def test_vehicle_filter(self):
        question = "front caliper bracket bolt torque"
        everything = retrieve.shortlist(self.conn, question, k=200)
        self.assertIn("Larch pickup", {c["vehicle"] for c in everything})
        for vehicle, other in (
            ("Tarn sedan", "Larch pickup"),
            ("Larch pickup", "Tarn sedan"),
        ):
            with self.subTest(vehicle=vehicle):
                rows = retrieve.shortlist(self.conn, question, k=200, vehicle=vehicle)
                self.assertTrue(rows)
                self.assertNotIn(other, {c["vehicle"] for c in rows})
                self.assertIn(vehicle, {c["vehicle"] for c in rows})
                # The filter only removes rows; it keeps the rank order and the projection.
                kept = [
                    c for c in everything if c["vehicle"] in (vehicle, "all vehicles")
                ]
                self.assertEqual(rows, kept)
        # Documents for every vehicle stay in a filtered shortlist.
        rows = retrieve.shortlist(self.conn, "jack stands", k=200, vehicle="Tarn sedan")
        self.assertIn("all vehicles", {c["vehicle"] for c in rows})
        self.assertEqual(
            retrieve.shortlist(self.conn, question, k=3, vehicle="Tarn sedan"),
            retrieve.shortlist(self.conn, question, k=200, vehicle="Tarn sedan")[:3],
        )

    def test_rows_carry_what_the_later_steps_need(self):
        row = retrieve.shortlist(self.conn, "crush washer")[0]
        self.assertEqual(
            sorted(row),
            [
                "body",
                "doc",
                "id",
                "section",
                "synthetic",
                "system",
                "title",
                "type",
                "vehicle",
            ],
        )


if __name__ == "__main__":
    unittest.main()
