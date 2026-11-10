import builtins
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import catalog

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "prompts" / "session-catalog-v1.json"
FIRST_SIGNAL = ROOT / "evals" / "first_signal.jsonl"
KINDS = ("questions", "board_questions", "board_replies")


class CatalogShapeTests(unittest.TestCase):
    def setUp(self):
        self.raw = json.loads(CATALOG.read_text(encoding="utf-8"))

    def test_catalog_shape(self):
        raw = self.raw
        self.assertEqual(raw["status"], "pending Travis's approval")
        self.assertEqual(raw["roster"], "roster.example.json")
        self.assertTrue((ROOT / raw["roster"]).is_file())
        ids = [e["id"] for kind in KINDS for e in raw[kind]]
        self.assertEqual(len(ids), len(set(ids)), "every catalog id is unique")
        for kind in KINDS:
            self.assertTrue(raw[kind], f"{kind} is empty")
            for entry in raw[kind]:
                self.assertTrue(entry["text"].strip())
                self.assertIsInstance(entry["variants"], list)
        # The states the script must reach, by the state each Ask line is written for.
        states = " ".join(e["state"] for e in raw["questions"])
        for state in (
            "PASS",
            "QUOTED hazard",
            "QUOTED steps",
            "FAIL",
            "NONE",
            "chooser",
        ):
            self.assertIn(state, states)
        texts = {e["text"] for e in raw["questions"]}
        self.assertIn("What's the torque on the rear wheel bearing nut?", texts)
        board = {catalog.normalise(e["text"]) for e in raw["board_questions"]}
        self.assertIn(
            catalog.normalise("What's the torque on the rear wheel bearing nut?"), board
        )
        edited = [e for e in raw["board_questions"] if "edited" in e["source"]]
        self.assertTrue(edited, "an edited draft is scripted")
        resaid = [e for e in raw["questions"] if e["variants"]]
        self.assertTrue(resaid, "re-say variants are scripted")

    def test_every_line_comes_from_corpus_or_first_signal_only(self):
        rows = {
            r["id"]: r
            for r in (
                json.loads(line) for line in FIRST_SIGNAL.read_text().splitlines()
            )
        }
        stems = {p.stem for p in (ROOT / "corpus").glob("*.md")}
        ids = {e["id"] for kind in KINDS for e in self.raw[kind]}
        for kind in KINDS:
            for entry in self.raw[kind]:
                source = entry["source"]
                with self.subTest(id=entry["id"], source=source):
                    self.assertNotIn("pool", source)
                    if source.startswith("evals/"):
                        name, _, row = source.partition("#")
                        self.assertEqual(name, "evals/first_signal.jsonl")
                        self.assertEqual(
                            catalog.normalise(rows[row]["text"]),
                            catalog.normalise(entry["text"]),
                        )
                    elif source.startswith("corpus/"):
                        stem = source.removeprefix("corpus/").split(".md")[0]
                        self.assertIn(stem, stems)
                    elif source.startswith("edited draft of "):
                        self.assertIn(source.removeprefix("edited draft of "), ids)
                    else:
                        # The one line the controller gave verbatim, and lines that copy
                        # another catalog entry.
                        self.assertIn(
                            source,
                            ids | {"controller ruling: the board miss line"},
                        )

    def test_loading_reads_no_evals_file(self):
        opened = []
        real_open = builtins.open
        real_io_open = io.open

        def spy(file, *args, **kwargs):
            opened.append(str(file))
            return real_open(file, *args, **kwargs)

        def io_spy(file, *args, **kwargs):
            opened.append(str(file))
            return real_io_open(file, *args, **kwargs)

        with (
            patch("builtins.open", side_effect=spy),
            patch("io.open", side_effect=io_spy),
        ):
            loaded = catalog.load()
        self.assertTrue(opened)
        self.assertFalse([p for p in opened if "/evals/" in p], opened)
        self.assertEqual(loaded.status, "pending Travis's approval")


class CatalogMatchTests(unittest.TestCase):
    def setUp(self):
        self.catalog = catalog.load()

    def test_match_folds_case_space_punctuation_and_whats(self):
        line = "what's the torque on the rear caliper bracket bolts"
        found = self.catalog.match(line)
        self.assertIsNotNone(found)
        for said in (
            "  WHAT'S the torque  on the\trear caliper bracket bolts ",
            "What is the torque on the rear caliper bracket bolts.",
            "What's the torque on the rear caliper bracket bolts!",
            "what\u2019s the torque, on the rear caliper bracket bolts?",
        ):
            with self.subTest(said=said):
                self.assertEqual(self.catalog.match(said), found)
        # Words, numbers and units still have to match.
        self.assertIsNone(
            self.catalog.match("whats the torque on the rear caliper bracket bolts")
        )
        self.assertIsNone(
            self.catalog.match("what's the torque on the rear caliper bracket bolt")
        )
        self.assertIsNone(
            self.catalog.match("what's the torque on the front caliper bracket bolts")
        )

    def test_normalise_matches_the_device_rule(self):
        # The same cases web/src/lib/operation.test.ts runs against scriptKey.
        cases = json.loads(
            (ROOT / "tests" / "fixtures" / "script-key-cases.json").read_text()
        )["cases"]
        self.assertGreaterEqual(len(cases), 10)
        for said, key in cases:
            with self.subTest(said=said):
                self.assertEqual(catalog.normalise(said), key)

    def test_a_variant_may_fold_onto_its_own_line(self):
        good = json.loads(CATALOG.read_text())
        line = dict(good["board_replies"][0])
        line["variants"] = [line["text"].upper() + "!"]
        data = {**good, "board_replies": [line, *good["board_replies"][1:]]}
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "c.json"
            path.write_text(json.dumps(data))
            loaded = catalog.load(path)
        self.assertEqual(loaded.match(line["text"] + ".", kind="board_replies"), line["id"])

    def test_variant_maps_to_its_line(self):
        self.assertEqual(
            self.catalog.match("What's the torque on the rear caliper bracket bolts?"),
            self.catalog.match("what's the torque on the rear caliper bracket bolts"),
        )

    def test_script_offers_each_line_with_its_variants(self):
        # The device maps any approved form to its line, so it needs the variants, not just the
        # canonical text (the r-not-in-docs variant has a different key from its line).
        script = self.catalog.script()
        self.assertEqual(set(script), set(KINDS))
        for kind in KINDS:
            lines = getattr(self.catalog, kind)
            self.assertEqual(
                script[kind],
                [{"id": l.id, "text": l.text, "variants": list(l.variants)} for l in lines],
            )
        reply = next(r for r in script["board_replies"] if r["id"] == "r-not-in-docs")
        self.assertIn(
            "It's not in our documents. Ask the shop foreman before you start.",
            reply["variants"],
        )
        self.assertNotEqual(
            catalog.normalise(reply["variants"][0]), catalog.normalise(reply["text"])
        )

    def test_kinds_are_separate(self):
        reply = self.catalog.board_replies[0].text
        self.assertIsNone(self.catalog.match(reply))
        self.assertIsNotNone(self.catalog.match(reply, kind="board_replies"))
        self.assertIsNotNone(self.catalog.match_any(reply))
        with self.assertRaises(ValueError):
            self.catalog.match(reply, kind="pool")

    def test_strict_loader(self):
        good = json.loads(CATALOG.read_text())
        cases = {
            "extra top-level key": {**good, "extra": 1},
            "duplicate id": {
                **good,
                "board_replies": good["board_replies"] + [good["board_replies"][0]],
            },
            "empty line": {
                **good,
                "board_replies": [{**good["board_replies"][0], "text": "  "}],
            },
            "one line under two ids": {
                **good,
                "board_replies": good["board_replies"]
                + [{**good["board_replies"][0], "id": "r-copy"}],
            },
            "two lines that fold together": {
                **good,
                "board_replies": good["board_replies"]
                + [
                    {
                        **good["board_replies"][0],
                        "id": "r-folded",
                        "text": good["board_replies"][0]["text"].upper() + "?",
                        "variants": [],
                    }
                ],
            },
        }
        for name, data in cases.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as d:
                path = Path(d) / "c.json"
                path.write_text(json.dumps(data))
                with self.assertRaises(ValueError):
                    catalog.load(path)


if __name__ == "__main__":
    unittest.main()
