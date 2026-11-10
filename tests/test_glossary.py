import json
import re
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from app import gates, glossary, retrieve
from app.config import load_settings
from app.pipeline import Pipeline


class GlossaryTests(unittest.TestCase):
    def test_terms_are_absent_and_meanings_present(self):
        """Known-answer anchor: through the FTS tokenizer on a fresh index, no crew word is in
        the corpus and every meaning is."""
        g = glossary.load()
        with tempfile.TemporaryDirectory() as tmp:
            pipeline = Pipeline(load_settings(environ={}), Path(tmp), clients=None)
            with closing(sqlite3.connect(pipeline.paths.index)) as conn:

                def count(phrase):
                    return conn.execute(
                        "select count(*) from chunks_fts where chunks_fts match ?",
                        (f'"{phrase}"',),
                    ).fetchone()[0]

                self.assertTrue(g.terms)
                for term, means in g.terms.items():
                    self.assertEqual(count(term), 0, f"{term} is already in the corpus")
                    for m in means:
                        self.assertGreater(count(m), 0, f"{m} ({term}) is not in the corpus")

    def test_load_refuses_bad_terms(self):
        stop = sorted(retrieve.STOPWORDS)[0]
        bad = {
            "multiword": {"term": "brake juice", "means": ["fluid"]},
            "uppercase": {"term": "Juice", "means": ["fluid"]},
            "stopword": {"term": stop, "means": ["fluid"]},
            "empty means": {"term": "juice", "means": []},
            "punctuation": {"term": "juice", "means": ["flu.id"]},
            "quote": {"term": "juice", "means": ['flu"id']},
        }
        cases = {k: [v] for k, v in bad.items()}
        cases["duplicate"] = [
            {"term": "juice", "means": ["fluid"]},
            {"term": "juice", "means": ["oil"]},
        ]
        for name, terms in cases.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "g.json"
                path.write_text(json.dumps({"version": "t", "note": "", "terms": terms}))
                with self.assertRaises(ValueError):
                    glossary.load(path)

    def test_ask_paths_are_untouched(self):
        g = glossary.load()
        self.assertFalse(set(g.terms) & set(retrieve.ALIASES))
        self.assertEqual(retrieve.terms("brake juice"), ["brake", "juice"])
        self.assertNotIn(
            "fluid", gates.request("how much brake juice", [], gates.VOCAB).parts
        )


if __name__ == "__main__":
    unittest.main()
