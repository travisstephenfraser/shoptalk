import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from app import db

ROOT = Path(__file__).resolve().parent.parent

DOC = """---
title: Front brake pad replacement
vehicle: Tarn sedan
---

SYNTHETIC banner that is not a chunk.

## [task] Overview

Takes about one hour.

## [step] 5. Fit new pads and torque

Tighten the bracket bolts to 79 ft-lb.
Second line of the same section.

## [hazard] Brake dust

Never blow it off with compressed air.
"""


class ParseDoc(unittest.TestCase):
    def test_each_typed_heading_becomes_one_chunk_numbered_from_one(self):
        chunks = db.parse_doc(DOC, "front-brake-pads")
        self.assertEqual(
            [c["id"] for c in chunks],
            ["front-brake-pads#1", "front-brake-pads#2", "front-brake-pads#3"],
        )
        self.assertEqual([c["type"] for c in chunks], ["task", "step", "hazard"])
        self.assertEqual(chunks[1]["section"], "5. Fit new pads and torque")

    def test_chunks_carry_the_title_and_vehicle_from_the_front_matter(self):
        chunk = db.parse_doc(DOC, "front-brake-pads")[0]
        self.assertEqual(
            (chunk["doc"], chunk["title"], chunk["vehicle"]),
            ("front-brake-pads", "Front brake pad replacement", "Tarn sedan"),
        )

    def test_body_keeps_every_line_of_the_section_and_nothing_before_the_first_heading(
        self,
    ):
        chunks = db.parse_doc(DOC, "front-brake-pads")
        self.assertEqual(
            chunks[1]["body"],
            "Tighten the bracket bolts to 79 ft-lb.\nSecond line of the same section.",
        )
        self.assertFalse(any("SYNTHETIC" in c["body"] for c in chunks))

    def test_a_heading_without_a_known_type_is_an_authoring_error(self):
        for heading in ("## Overview", "## [steps] Overview", "## [] Overview"):
            with self.assertRaises(ValueError, msg=heading):
                db.parse_doc(DOC.replace("## [task] Overview", heading), "x")

    def test_a_document_without_a_title_is_an_authoring_error(self):
        with self.assertRaises(ValueError):
            db.parse_doc(DOC.replace("title: Front brake pad replacement\n", ""), "x")


class Ingest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.corpus = Path(self.dir.name) / "corpus"
        self.corpus.mkdir()
        (self.corpus / "front-brake-pads.md").write_text(DOC, encoding="utf-8")
        self.path = Path(self.dir.name) / "app.db"

    def test_ingest_reports_chunk_counts_by_type(self):
        self.assertEqual(
            db.ingest(self.corpus, self.path), {"task": 1, "step": 1, "hazard": 1}
        )

    def test_ingest_twice_leaves_one_copy_of_each_chunk(self):
        db.ingest(self.corpus, self.path)
        db.ingest(self.corpus, self.path)
        with closing(sqlite3.connect(self.path)) as conn:
            self.assertEqual(
                conn.execute("select count(*) from chunks").fetchone()[0], 3
            )
            self.assertEqual(
                conn.execute("select count(*) from chunks_fts").fetchone()[0], 3
            )

    def test_the_search_index_covers_title_heading_and_body(self):
        db.ingest(self.corpus, self.path)
        with closing(sqlite3.connect(self.path)) as conn:
            for word in ("replacement", "torque", "compressed"):  # title, heading, body
                hits = conn.execute(
                    "select id from chunks_fts where chunks_fts match ?", (f'"{word}"',)
                ).fetchall()
                self.assertTrue(hits, word)

    def test_read_corpus_returns_every_chunk_and_skips_subfolders(self):
        (self.corpus / "sources").mkdir()
        (self.corpus / "sources" / "raw.md").write_text(
            "not a document", encoding="utf-8"
        )
        self.assertEqual(
            [c["id"] for c in db.read_corpus(self.corpus)],
            ["front-brake-pads#1", "front-brake-pads#2", "front-brake-pads#3"],
        )


class RealCorpus(unittest.TestCase):
    def test_every_gold_chunk_named_by_the_first_signal_questions_exists(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "app.db"
            db.ingest(ROOT / "corpus", path)
            with closing(sqlite3.connect(path)) as conn:
                ids = {row[0] for row in conn.execute("select id from chunks")}
        rows = [
            json.loads(line)
            for line in (ROOT / "evals" / "first_signal.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
            if line.strip()
        ]
        self.assertEqual(len(rows), 25)
        missing = {g for row in rows for g in row["gold"]} - ids
        self.assertEqual(missing, set())


if __name__ == "__main__":
    unittest.main()
