import json
import re
import sqlite3
import subprocess
import sys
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
        alias = sorted(retrieve.ALIASES)[0]
        bad = {
            "multiword": {"term": "brake juice", "means": ["fluid"]},
            "uppercase": {"term": "Juice", "means": ["fluid"]},
            "stopword": {"term": stop, "means": ["fluid"]},
            "empty means": {"term": "juice", "means": []},
            "punctuation": {"term": "juice", "means": ["flu.id"]},
            "quote": {"term": "juice", "means": ['flu"id']},
            "alias": {"term": alias, "means": ["fluid"]},
            "no term": {"means": ["fluid"]},
            "no means": {"term": "juice"},
        }
        good = {"version": "glossary-v1", "note": "", "terms": []}
        cases = {k: {**good, "terms": [v]} for k, v in bad.items()}
        cases["duplicate"] = {
            **good,
            "terms": [
                {"term": "juice", "means": ["fluid"]},
                {"term": "juice", "means": ["oil"]},
            ],
        }
        cases["wrong version"] = {**good, "version": "glossary-v2"}
        for key in good:
            cases[f"no {key}"] = {k: v for k, v in good.items() if k != key}
        for name, raw in cases.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "g.json"
                path.write_text(json.dumps(raw), encoding="utf-8")
                with self.assertRaises(ValueError):
                    glossary.load(path)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "g.json"
            path.write_text(json.dumps(good), encoding="utf-8")
            self.assertEqual(glossary.load(path).terms, {})

    def test_load_names_its_encoding(self):
        """A read that leans on the locale's encoding raises EncodingWarning under this flag."""
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "warn_default_encoding",
                "-W",
                "error::EncodingWarning",
                "-c",
                "from app import glossary; glossary.load()",
            ],
            cwd=Path(__file__).resolve().parents[1],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_ask_paths_are_untouched(self):
        g = glossary.load()
        self.assertFalse(set(g.terms) & set(retrieve.ALIASES))
        self.assertEqual(retrieve.terms("brake juice"), ["brake", "juice"])
        self.assertNotIn(
            "fluid", gates.request("how much brake juice", [], gates.VOCAB).parts
        )
        root = Path(__file__).resolve().parents[1]
        for source in ("app/retrieve.py", "app/gates.py"):
            text = (root / source).read_text(encoding="utf-8")
            self.assertFalse("glossary" in text.lower(), f"{source} mentions the glossary")


if __name__ == "__main__":
    unittest.main()
