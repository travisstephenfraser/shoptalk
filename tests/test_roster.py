import json
import tempfile
import unittest
from pathlib import Path

from app import roster

EXAMPLE = Path(__file__).resolve().parent.parent / "roster.example.json"


class RosterTests(unittest.TestCase):
    def write(self, rows):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        p = Path(d.name) / "r.json"
        p.write_text(json.dumps(rows))
        return p

    def test_example_loads(self):
        people = roster.load(EXAMPLE)
        self.assertEqual(
            [(e.id, e.name, e.role, e.bay) for e in people],
            [("4417", "Jordan R.", "technician", "Bay 3"), ("5120", "Dana M.", "lead", "Bay 1"),
             ("3301", "Chris P.", "technician", "Bay 2"), ("2208", "Priya S.", "technician", "Bay 4")],
        )

    def test_rejects_duplicate_id(self):
        row = {"id": "1", "name": "A", "role": "lead", "bay": "Bay 1"}
        with self.assertRaises(ValueError):
            roster.load(self.write([row, dict(row, name="B")]))

    def test_rejects_unknown_role(self):
        with self.assertRaises(ValueError):
            roster.load(self.write([{"id": "1", "name": "A", "role": "admin", "bay": "Bay 1"}]))


if __name__ == "__main__":
    unittest.main()
