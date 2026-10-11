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
            blind.parse(reply),
            ["how tight is it?", "what size socket", "which way does it turn"],
        )

    def test_an_empty_reply_is_an_error(self):
        with self.assertRaises(ValueError):
            blind.parse("\n  \n")


class Write(unittest.TestCase):
    CHUNKS = [
        {
            "id": "a#1",
            "doc": "a",
            "title": "Job A",
            "vehicle": "Tarn sedan",
            "section": "Overview",
            "body": "SECRET BODY ONE",
        },
        {
            "id": "a#2",
            "doc": "a",
            "title": "Job A",
            "vehicle": "Tarn sedan",
            "section": "1. Drain",
            "body": "SECRET BODY TWO",
        },
        {
            "id": "b#1",
            "doc": "b",
            "title": "Job B",
            "vehicle": "all vehicles",
            "section": "Lifts",
            "body": "SECRET BODY THREE",
        },
    ]

    def test_one_request_per_document_and_no_passage_text_leaves(self):
        sent = []

        def send(body):
            sent.append(body)
            return {
                "choices": [
                    {"message": {"content": "how long does it take\nwhat do i need"}}
                ]
            }

        rows = blind.write(self.CHUNKS, send=send)
        self.assertEqual(len(sent), 2)
        self.assertEqual([r["doc"] for r in rows], ["a", "a", "b", "b"])
        self.assertFalse(any("SECRET" in json.dumps(body) for body in sent))
        self.assertIn("Job B (all vehicles)", sent[1]["messages"][0]["content"])


class Batches(unittest.TestCase):
    def test_a_new_batch_goes_after_the_old_lines_and_is_numbered(self):
        first = blind.add_batch([], [{"doc": "a", "text": "q1"}])
        both = blind.add_batch(first, [{"doc": "a", "text": "q2"}])
        self.assertEqual(
            [(r["text"], r["batch"]) for r in both], [("q1", 1), ("q2", 2)]
        )


if __name__ == "__main__":
    unittest.main()
