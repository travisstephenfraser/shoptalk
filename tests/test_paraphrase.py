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
            paraphrase.shared("am i tightening the plugs", chunk, []),
            ["tightening", "plugs"],
        )


class Problems(unittest.TestCase):
    CHUNKS = [
        {
            "id": "oil#1",
            "section": "Drain",
            "body": "Tighten the drain plug to 30 ft-lb.",
        }
    ]

    def rows(self, text, kind="paraphrase"):
        return [{"id": "q1", "kind": kind, "text": text, "gold": ["oil#1"]}]

    def test_a_paraphrase_that_shares_a_word_is_reported(self):
        found = paraphrase.problems(
            self.rows("how far do i tighten the plug"), self.CHUNKS, ["plug"]
        )
        self.assertEqual(found, ["q1: shares ['tighten'] with oil#1"])

    def test_a_paraphrase_made_only_of_exempt_words_is_reported(self):
        found = paraphrase.problems(
            self.rows("the drain plug"), self.CHUNKS, ["drain", "plug"]
        )
        self.assertEqual(
            found, ["q1: every word is exempt, so this is a direct question"]
        )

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
