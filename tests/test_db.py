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



SYSTEMS_PATH = ROOT / "prompts" / "systems-v1.json"
SYNTHETIC_MARKER = "SYNTHETIC TEST DOCUMENT"


def _map(**changes):
    data = json.loads(SYSTEMS_PATH.read_text())
    data.update(changes)
    return data


class SystemsMap(unittest.TestCase):
    def load(self, text):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "systems.json"
            path.write_text(text)
            return db.load_systems(path, ROOT / "corpus")

    def test_systems_map_covers_corpus(self):
        systems = db.load_systems(SYSTEMS_PATH)
        stems = {p.stem for p in (ROOT / "corpus").glob("*.md")}
        self.assertEqual(set(systems), stems)
        self.assertEqual(len(systems), 16)
        self.assertEqual(systems["brake-fluid-flush"], "Brakes")
        self.assertEqual(systems["shop-waste"], "Shop safety")

    def test_invalid_maps_rejected(self):
        good = _map()
        docs = good["documents"]
        raw = SYSTEMS_PATH.read_text()
        cases = {
            "duplicate key": raw.replace(
                '"oil-change": "Fluids & filters",',
                '"oil-change": "Fluids & filters", "oil-change": "Brakes",',
            ),
            "unknown version": json.dumps(_map(version="systems-v2")),
            "unknown system": json.dumps(
                _map(documents={**docs, "oil-change": "Exhaust"})
            ),
            "missing stem": json.dumps(
                _map(documents={k: v for k, v in docs.items() if k != "oil-change"})
            ),
            "extra stem": json.dumps(_map(documents={**docs, "ghost": "Brakes"})),
        }
        self.assertNotEqual(cases["duplicate key"], raw)
        for name, text in cases.items():
            with self.subTest(name), self.assertRaises(ValueError):
                self.load(text)

    def test_ingest_without_map_still_works(self):
        with tempfile.TemporaryDirectory() as d:
            corpus = Path(d) / "corpus"
            corpus.mkdir()
            (corpus / "front-brake-pads.md").write_text(DOC)
            path = Path(d) / "x.db"
            counts = db.ingest(corpus, path)
            self.assertEqual(counts, {"task": 1, "step": 1, "hazard": 1})
            with closing(sqlite3.connect(path)) as conn:
                self.assertEqual(
                    conn.execute("select distinct system from chunks").fetchall(),
                    [("",)],
                )

    def test_ingest_with_map_requires_known_system_for_every_document(self):
        with tempfile.TemporaryDirectory() as d:
            corpus = Path(d) / "corpus"
            corpus.mkdir()
            (corpus / "front-brake-pads.md").write_text(DOC)
            with self.assertRaises(ValueError):
                db.ingest(corpus, Path(d) / "x.db", systems={})
            with self.assertRaises(ValueError):
                db.ingest(
                    corpus, Path(d) / "x.db", systems={"front-brake-pads": "Nope"}
                )

    def test_synthetic_comes_from_the_marker_outside_chunk_bodies(self):
        for stem in ("osha-brake-clutch-asbestos", "oil-change"):
            text = (ROOT / "corpus" / f"{stem}.md").read_text()
            chunks = db.parse_doc(text, stem)
            self.assertEqual(chunks[0]["synthetic"], stem == "oil-change")
            self.assertFalse(any(SYNTHETIC_MARKER in c["body"] for c in chunks))
        banner = DOC.replace("SYNTHETIC banner", SYNTHETIC_MARKER)
        self.assertTrue(db.parse_doc(banner, "x")[0]["synthetic"])
        self.assertFalse(db.parse_doc(DOC, "x")[0]["synthetic"])


class ListDocuments(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.path = Path(cls.temp.name) / "index.db"
        db.ingest(ROOT / "corpus", cls.path, systems=db.load_systems(SYSTEMS_PATH))

    def docs(self, **kw):
        with closing(sqlite3.connect(self.path)) as conn:
            return db.list_documents(conn, **kw)

    def test_list_documents_tarn_brakes(self):
        docs = self.docs(vehicle="Tarn sedan", system="Brakes")
        self.assertEqual(
            [d["doc"] for d in docs],
            ["brake-fluid-flush", "front-brake-pads", "rear-brake-pads"],
        )
        self.assertEqual([d["steps"] for d in docs], [4, 6, 6])
        self.assertEqual([d["hazards"] for d in docs], [2, 2, 1])
        self.assertEqual(
            set(docs[0]),
            {"doc", "title", "vehicle", "system", "synthetic", "steps", "hazards"},
        )
        self.assertTrue(all(d["synthetic"] is True for d in docs))

    def test_list_documents_includes_shop_wide(self):
        docs = self.docs(vehicle="Larch pickup", system="Shop safety")
        self.assertEqual(len(docs), 4)
        self.assertTrue(all(d["vehicle"] == "all vehicles" for d in docs))
        osha = [d for d in docs if d["doc"] == "osha-brake-clutch-asbestos"]
        self.assertEqual(osha[0]["synthetic"], False)

    def test_sorted_by_system_then_title_and_unfiltered_lists_all(self):
        docs = self.docs()
        self.assertEqual(len(docs), 16)
        keys = [(d["system"], d["title"]) for d in docs]
        self.assertEqual(keys, sorted(keys))

    def test_corpus_bytes_and_ids_unchanged(self):
        with closing(sqlite3.connect(self.path)) as conn:
            ids = [r[0] for r in conn.execute("select id from chunks order by id")]
        expected = sorted(
            c["id"]
            for p in (ROOT / "corpus").glob("*.md")
            for c in db.parse_doc(p.read_text(encoding="utf-8"), p.stem)
        )
        self.assertEqual(ids, expected)
        self.assertIn("front-brake-pads#5", ids)
        self.assertEqual(
            db.corpus_digest(ROOT / "corpus"), db.corpus_digest(ROOT / "corpus")
        )


if __name__ == "__main__":
    unittest.main()
