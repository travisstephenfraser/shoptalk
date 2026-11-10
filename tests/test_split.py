import hashlib
import json
import random
import tempfile
import unittest
from pathlib import Path

from evals import questions, split

DOC = """---
title: Shop notes
vehicle: all vehicles
---

## [step] Bolts

Tighten the bolts to 79 ft-lb.
"""
TARN = DOC.replace("Shop notes", "Tarn notes").replace("all vehicles", "Tarn sedan")


def pool():
    rows = [
        {
            "id": f"m{i}",
            "kind": "direct",
            "type": "step",
            "text": f"old question {i}",
            "gold": ["notes#1"],
            "by": "m1",
        }
        for i in range(3)
    ]
    for kind, count in (
        ("paraphrase", 45),
        ("direct", 22),
        ("confuser", 22),
        ("unanswerable", 22),
    ):
        for i in range(count):
            row = {
                "id": f"{kind[0]}{i:03}",
                "kind": kind,
                "type": "step",
                "text": f"{kind} question {i}",
                "gold": ["notes#1"],
                "by": "author",
            }
            if kind == "confuser":
                row["sub"] = "two_values"
            if kind == "unanswerable":
                row.update(gold=[], sub="detail_absent")
            rows.append(row)
    return rows


def dump(rows):
    return "".join(json.dumps(r) + "\n" for r in rows)


class Assign(unittest.TestCase):
    def test_the_test_set_has_its_quota_of_each_kind(self):
        rows = {r["id"]: r for r in pool()}
        test = split.assign(list(rows.values()), "alder")["test"]
        counts = {k: sum(rows[i]["kind"] == k for i in test) for k in split.TEST_QUOTA}
        self.assertEqual(counts, split.TEST_QUOTA)

    def test_a_milestone_1_row_is_never_a_test_row(self):
        done = split.assign(pool(), "alder")
        self.assertLessEqual({"m0", "m1", "m2"}, set(done["dev"]))
        self.assertEqual(len(done["dev"]) + len(done["test"]), len(pool()))

    def test_the_split_does_not_depend_on_row_order(self):
        rows = pool()
        shuffled = random.Random(7).sample(rows, len(rows))
        self.assertEqual(split.assign(rows, "alder"), split.assign(shuffled, "alder"))

    def test_a_different_word_gives_a_different_split(self):
        self.assertNotEqual(
            split.assign(pool(), "alder"), split.assign(pool(), "birch")
        )

    def test_the_split_needs_a_word(self):
        with self.assertRaises(ValueError):
            split.assign(pool(), "")

    def test_too_few_new_rows_is_an_error(self):
        with self.assertRaises(ValueError):
            split.assign([r for r in pool() if r["kind"] != "confuser"], "alder")


class Lock(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.root = Path(self.dir.name)
        (self.root / "corpus").mkdir()
        (self.root / "evals").mkdir()
        (self.root / "corpus" / "notes.md").write_text(DOC, encoding="utf-8")
        self.p = split.paths(self.root)
        self.p["exempt"].write_text("bolt\n", encoding="utf-8")
        self.p["m1"].write_text(
            dump({"id": f"m{i}"} for i in range(3)), encoding="utf-8"
        )
        self.p["pool"].write_text(dump(pool()), encoding="utf-8")

    def test_structure_rows_reads_the_pool_before_the_lock_and_both_files_after(self):
        self.assertEqual(len(split.structure_rows(self.root)), 114)
        split.lock("alder", self.root)
        self.assertEqual(len(split.structure_rows(self.root)), 114)

    def test_locking_writes_both_files_and_removes_the_pool(self):
        split.lock("alder", self.root)
        self.assertFalse(self.p["pool"].exists())
        self.assertEqual(len(split.load("dev", self.root)), 14)
        self.assertEqual(len(questions.read(self.p["test"])), 100)

    def test_the_test_rows_are_closed_until_the_freeze_names_this_lock(self):
        split.lock("alder", self.root)
        with self.assertRaises(RuntimeError):
            split.load("test", self.root)
        self.p["freeze"].write_text("{}", encoding="utf-8")
        with self.assertRaises(RuntimeError):
            split.load("test", self.root)
        digest = hashlib.sha256(self.p["lock"].read_bytes()).hexdigest()
        self.p["freeze"].write_text(json.dumps({"lock": digest}), encoding="utf-8")
        self.assertEqual(len(split.load("test", self.root)), 100)

    def test_the_split_is_locked_once(self):
        split.lock("alder", self.root)
        with self.assertRaises(FileExistsError):
            split.lock("birch", self.root)

    def test_an_edited_test_row_is_refused(self):
        split.lock("alder", self.root)
        rows = questions.read(self.p["test"])
        rows[0]["text"] += " really"
        self.p["test"].write_text(dump(rows), encoding="utf-8")
        with self.assertRaises(RuntimeError):
            split.load("dev", self.root)

    def test_a_corpus_change_after_the_lock_is_refused(self):
        split.lock("alder", self.root)
        changed = DOC + "\n## [step] More\n\nText.\n"
        (self.root / "corpus" / "notes.md").write_text(changed, encoding="utf-8")
        with self.assertRaises(RuntimeError):
            split.load("dev", self.root)

    def test_an_exempt_list_change_after_the_lock_is_refused(self):
        split.lock("alder", self.root)
        self.p["exempt"].write_text("bolt\ntighten\n", encoding="utf-8")
        with self.assertRaises(RuntimeError):
            split.load("dev", self.root)

    def test_a_dev_row_can_be_corrected_but_not_added_or_removed(self):
        split.lock("alder", self.root)
        rows = questions.read(self.p["dev"])
        rows[0]["text"] += " please"
        self.p["dev"].write_text(dump(rows), encoding="utf-8")
        self.assertEqual(len(split.load("dev", self.root)), 14)
        self.p["dev"].write_text(dump(rows[1:]), encoding="utf-8")
        with self.assertRaises(RuntimeError):
            split.load("dev", self.root)

    def test_a_pool_with_a_broken_row_is_not_locked(self):
        rows = pool()
        rows[5]["kind"] = "easy"
        self.p["pool"].write_text(dump(rows), encoding="utf-8")
        with self.assertRaises(ValueError):
            split.lock("alder", self.root)
        self.assertFalse(self.p["lock"].exists())
        self.assertTrue(self.p["pool"].exists())

    def test_only_the_milestone_1_rows_may_be_marked_m1(self):
        rows = pool()
        rows[10]["by"] = "m1"
        self.p["pool"].write_text(dump(rows), encoding="utf-8")
        with self.assertRaises(ValueError):
            split.lock("alder", self.root)

    def test_a_pool_where_the_vehicle_word_gives_the_answer_away_is_not_locked(self):
        (self.root / "corpus" / "tarn.md").write_text(TARN, encoding="utf-8")
        rows = pool()
        for row in rows:
            if row["gold"]:
                row["gold"] = ["tarn#1"]
                row["text"] += " on the tarn"
        self.p["pool"].write_text(dump(rows), encoding="utf-8")
        with self.assertRaises(ValueError) as caught:
            split.lock("alder", self.root)
        self.assertIn("gives the answer away", str(caught.exception))

    def test_there_are_only_two_splits(self):
        split.lock("alder", self.root)
        with self.assertRaises(ValueError):
            split.load("train", self.root)


if __name__ == "__main__":
    unittest.main()
