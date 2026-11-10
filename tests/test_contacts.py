import json
import re
import tempfile
import unittest
from pathlib import Path

from pydantic import SecretStr

from app import contacts, db, roster
from app.config import load_settings
from app.pipeline import Pipeline

ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / "corpus" / "contacts.json"
SYSTEMS = set(db.SYSTEMS)
VEHICLES = {"Tarn sedan", "Larch pickup"}
GOOD = {
    "id": "x-1",
    "name": "Test Parts",
    "kind": "Parts supplier",
    "phone": "555-0150",
    "hours": "7-5",
    "systems": ["Brakes"],
    "vehicle": "all vehicles",
    "owner": "Dana M.",
    "note": "Invented.",
}


class ContactsTests(unittest.TestCase):
    def load_rows(self, rows, note="SYNTHETIC. Invented."):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "c.json"
            path.write_text(
                json.dumps({"version": "contacts-v1", "note": note, "contacts": rows})
            )
            return contacts.load(path, systems=SYSTEMS, vehicles=VEHICLES)

    def test_bundled_contacts_load_and_are_synthetic(self):
        rows = contacts.load(systems=SYSTEMS, vehicles=VEHICLES)
        self.assertEqual(len(rows), 7)
        self.assertEqual(len({c.id for c in rows}), 7)
        names = {p.name for p in roster.load(ROOT / "roster.example.json")}
        for c in rows:
            self.assertRegex(c.phone, r"^555-01\d\d$")
            self.assertTrue(set(c.systems) <= SYSTEMS and c.systems)
            self.assertIn(c.owner, names)
            self.assertIn(c.vehicle, VEHICLES | {"all vehicles"})
        self.assertEqual({s for c in rows for s in c.systems}, SYSTEMS)
        raw = json.loads(FILE.read_text(encoding="utf-8"))
        self.assertTrue(raw["note"].startswith("SYNTHETIC"))
        self.assertEqual(
            sorted(c.kind for c in rows),
            sorted(
                [
                    "Parts supplier",
                    "Tow",
                    "Tool repair",
                    "Waste hauler",
                    "Safety line",
                    "Brake machine shop",
                    "Truck parts",
                ]
            ),
        )
        shop = next(c for c in rows if c.kind == "Brake machine shop")
        self.assertEqual(shop.vehicle, "Tarn sedan")
        self.assertIn("Dana", shop.note)

    def test_load_refuses_bad_rows(self):
        self.assertEqual(len(self.load_rows([GOOD])), 1)
        missing = {k: v for k, v in GOOD.items() if k != "owner"}
        for label, rows in {
            "phone": [{**GOOD, "phone": "415-555-2671"}],
            "system": [{**GOOD, "systems": ["Plumbing"]}],
            "vehicle": [{**GOOD, "vehicle": "Zephyr van"}],
            "duplicate": [GOOD, {**GOOD}],
            "missing": [missing],
            "extra": [{**GOOD, "email": "a@b.c"}],
        }.items():
            with self.subTest(label), self.assertRaises(ValueError):
                self.load_rows(rows)
        with self.assertRaises(ValueError):
            self.load_rows([GOOD], note="Real numbers.")

    def test_contacts_are_not_in_the_index(self):
        rows = contacts.load(systems=SYSTEMS, vehicles=VEHICLES)
        with tempfile.TemporaryDirectory() as tmp:
            settings = load_settings(environ={}).model_copy(
                update={"session_token": SecretStr("a" * 64)}
            )
            pipeline = Pipeline(settings, Path(tmp) / "data")
            text = "\n".join(
                str(v) for c in pipeline.chunks for v in c.values()
            ).lower()
        self.assertTrue(text)
        for c in rows:
            self.assertNotIn(c.name.lower(), text)


if __name__ == "__main__":
    unittest.main()
