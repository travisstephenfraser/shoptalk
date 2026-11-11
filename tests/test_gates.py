"""The rebuilt context gates, on the real 16-document corpus, measured against Patrick's frozen gates.

Every value in `corpus/` is invented. The replay rows in `tests/fixtures/gate_cases.jsonl` were
written from the corpus text, not from the gate's output; see the fixture's `note` fields.
"""

import contextlib
import dataclasses
import hashlib
import json
import re
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import db, gates, retrieve
from evals import confusers
from tests.fixtures import gates_baseline

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = ROOT / "tests" / "fixtures" / "gate_cases.jsonl"
FLIPS = ROOT / "docs" / "results" / "gate-flips.md"
# `evals/exempt.txt` is the paraphrase rule's instrument and part of the split-lock hash. Its bytes
# at 0da966d; the gate vocabulary was copied from it once and it is never edited.
EXEMPT_SHA256 = "87a90f112535fcebbf3f0ecd0e595d583a9913cd0d99b88bf181f5e4a661ff85"
TARN, LARCH = "Tarn sedan", "Larch pickup"


def load_index(directory):
    path = Path(directory) / "index.sqlite3"
    db.ingest(ROOT / "corpus", path)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    chunks = [dict(r) for r in conn.execute("select * from chunks")]
    conn.row_factory = None
    return conn, chunks


def baseline_text(text, vehicle):
    """Patrick's gates take no chip, so a chip is said aloud for them: a set vehicle counts as named."""
    return text if vehicle is None else f"{text} on the {vehicle.lower()}"


def flip_rows(section, level=2):
    """(case, context, pick) for each table row under the `<section>` heading of gate-flips.md.

    `level` is the heading depth: a `##` section includes its `###` subsections, and a `###`
    subsection ends at the next heading of depth three or less."""
    text = FLIPS.read_text()
    hashes = "#" * level
    match = re.search(
        rf"^{hashes} {re.escape(section)}\n(.*?)(?=^#{{1,{level}}} |\Z)",
        text,
        re.M | re.S,
    )
    if match is None:
        raise AssertionError(f"gate-flips.md has no '{hashes} {section}' section")
    rows = set()
    for line in match.group(1).splitlines():
        cells = [c.strip().strip("`") for c in line.strip().strip("|").split("|")]
        if (
            line.startswith("|")
            and len(cells) >= 3
            and cells[0] not in ("case", "")
            and not set(cells[0]) <= set("-: ")
        ):
            rows.add((cells[0], cells[1], cells[2]))
    return rows


class GateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.dir.cleanup)
        cls.conn, cls.chunks = load_index(cls.dir.name)
        cls.addClassCleanup(cls.conn.close)
        cls.by_id = {c["id"]: c for c in cls.chunks}
        cls.vocab = gates.load_vocab()

    def check(self, text, pick, vehicle=None, chunks=None):
        chunks = self.chunks if chunks is None else chunks
        chunk = next(c for c in chunks if c["id"] == pick)
        return gates.check(text, chunk, chunks, self.vocab, vehicle=vehicle)

    def docs(self, result):
        return {c["doc"] for c in result.candidates}

    def test_vocabulary_versioned(self):
        exempt = ROOT / "evals" / "exempt.txt"
        self.assertEqual(hashlib.sha256(exempt.read_bytes()).hexdigest(), EXEMPT_SHA256)
        path = ROOT / "prompts" / "gates-v1.txt"
        self.assertTrue(path.is_file())
        listed = {
            line.strip()
            for line in exempt.read_text().splitlines()
            if line.strip() and not line.startswith("#")
        }
        self.assertLessEqual(listed, set(self.vocab.words))
        self.assertLessEqual({"left", "right"}, set(self.vocab.words))
        self.assertEqual(self.vocab.plurals["pads"], "pad")
        self.assertEqual(self.vocab.plurals["batteries"], "battery")
        self.assertEqual(self.vocab.text, path.read_text())

    def test_plural_folding(self):
        self.assertEqual(gates.words("bolts"), gates.words("bolt"))
        self.assertEqual(gates.words("batteries"), {"battery"})
        self.assertLessEqual(
            {"brake", "pad", "shoe", "nut", "lug", "wrench", "plug", "caliper"},
            gates.words(
                "Brakes, pads and shoes; lug nuts, wrenches, spark plugs, calipers"
            ),
        )
        # Folding is the same on both sides, so a word never folds into another vocabulary word.
        self.assertNotIn("glas", gates.words("glass"))

    def test_same_job_two_vehicles(self):
        result = self.check("front caliper bracket bolt torque", "front-brake-pads#6")
        self.assertFalse(result.ok)
        self.assertEqual(result.reason, "ambiguous_job")
        self.assertEqual(
            self.docs(result), {"front-brake-pads", "front-brake-pads-larch"}
        )
        self.assertEqual(
            {c["chunk_id"] for c in result.candidates},
            {"front-brake-pads#6", "front-brake-pads-larch#6"},
        )
        for candidate in result.candidates:
            self.assertEqual(
                set(candidate), {"doc", "title", "vehicle", "section", "chunk_id"}
            )

    def test_side_ambiguity_kept(self):
        result = self.check(
            "caliper bracket bolt torque on the tarn sedan", "front-brake-pads#6"
        )
        self.assertEqual(result.reason, "ambiguous_job")
        self.assertIn("rear-brake-pads", self.docs(result))
        self.assertNotIn("front-brake-pads-larch", self.docs(result))

    def test_lug_nuts_no_vehicle(self):
        result = self.check("what's the torque on the lug nuts", "rear-brake-shoes#7")
        self.assertEqual(result.reason, "ambiguous_job")
        self.assertFalse(result.ok)

    def test_chip_resolves_vehicle(self):
        result = self.check(
            "front caliper bracket bolt torque", "front-brake-pads#6", vehicle=TARN
        )
        self.assertTrue(result.ok)
        self.assertEqual((result.reason, result.candidates), ("ok", []))
        larch = self.check(
            "front caliper bracket bolt torque",
            "front-brake-pads-larch#6",
            vehicle=LARCH,
        )
        self.assertTrue(larch.ok)
        # The chip also rules out a pick from the other vehicle.
        self.assertEqual(
            self.check(
                "front caliper bracket bolt torque",
                "front-brake-pads-larch#6",
                vehicle=TARN,
            ).reason,
            "context_mismatch",
        )

    def test_conflicting_chip_and_spoken_vehicle(self):
        text = "larch pickup front caliper bracket bolt torque"
        for pick in ("front-brake-pads#6", "front-brake-pads-larch#6"):
            with self.subTest(pick=pick):
                result = self.check(text, pick, vehicle=TARN)
                self.assertEqual(result.reason, "context_mismatch")
                self.assertEqual(result.candidates, [])
        # The conflict needs no pick, so the pipeline can refuse before an empty shortlist return.
        self.assertTrue(gates.vehicle_conflict(text, self.chunks, TARN))
        self.assertTrue(
            gates.vehicle_conflict("torque on my ford truck", self.chunks, TARN)
        )
        self.assertFalse(gates.vehicle_conflict(text, self.chunks, LARCH))
        self.assertFalse(gates.vehicle_conflict(text, self.chunks, None))
        self.assertFalse(
            gates.vehicle_conflict("lug nuts on my truck", self.chunks, TARN)
        )
        self.assertTrue(self.check(text, "front-brake-pads-larch#6", vehicle=LARCH).ok)

    def test_no_quantity_no_candidate(self):
        text = "what's the coolant capacity"
        with patch.object(gates, "PATRICK_VETO", False):
            result = self.check(text, "coolant-drain-refill#1")
        self.assertNotIn("shop-waste", self.docs(result))
        self.assertTrue(result.ok, result)
        # Patrick's gates refuse it ("coolant" is not one of his parts), so until the flip is
        # reviewed the shipped gate refuses it too, and offers no chooser.
        self.assertEqual(
            gates.patrick(text, self.by_id["coolant-drain-refill#1"], self.chunks),
            "ambiguous_job",
        )
        self.assertEqual(
            (
                self.check(text, "coolant-drain-refill#1").reason,
                self.check(text, "coolant-drain-refill#1").candidates,
            ),
            ("ambiguous_job", []),
        )
        # Shop waste mentions coolant without a capacity, so it cannot be the pick either.
        for pick in ("shop-waste#7", "shop-waste#2"):
            with self.subTest(pick=pick):
                self.assertEqual(self.check(text, pick).reason, "context_mismatch")

    def test_front_question_rejects_rear_pick(self):
        for vehicle in (None, TARN):
            with self.subTest(vehicle=vehicle):
                result = self.check(
                    "how tight do the front caliper bracket bolts go",
                    "rear-brake-pads#6",
                    vehicle=vehicle,
                )
                self.assertEqual(result.reason, "context_mismatch")

    def test_fixture_ids_hold_their_values(self):
        expected = {
            "front-brake-pads#6": "79",
            "front-brake-pads-larch#6": "129",
            "rear-brake-pads#7": "76",
            "rear-brake-shoes#7": "98",
        }
        for chunk_id, value in expected.items():
            with self.subTest(chunk_id=chunk_id):
                found = {
                    (q.kind, q.value, q.unit)
                    for sentence in gates.spans(self.by_id[chunk_id]["body"])
                    for q in gates.quantities(sentence)
                }
                self.assertIn(("torque", value, "ft-lb"), found)
        numeric = [
            json.loads(line)
            for line in FIXTURE.read_text().splitlines()
            if line.strip()
        ]
        numeric = [
            r
            for r in numeric
            if r.get("numeric")
            and r["pick"] in expected
            and ("bracket" in r["numeric"]["part"] or "lug" in r["numeric"]["part"])
        ]
        self.assertTrue(numeric)
        for row in numeric:
            self.assertEqual(row["numeric"]["value"], expected[row["pick"]], row)
            self.assertIn(
                f"{row['numeric']['value']} {row['numeric']['unit']}",
                self.by_id[row["pick"]]["body"],
            )

    def test_socket_size_is_not_torque_evidence(self):
        doc = {
            "doc": "demo",
            "title": "Bracket service",
            "vehicle": TARN,
            "section": "1. Remove",
            "type": "step",
            "synthetic": 1,
            "system": "",
        }
        chunks = [
            {
                **doc,
                "id": "demo#1",
                "body": "Remove the bracket bolts with a 17 mm socket. Tighten the slide pin bolts to 25 ft-lb.",
            }
        ]
        for text in (
            "what's the bracket bolt torque",
            "how thick is the bracket",
            "how tight do the bracket bolts go",
        ):
            with self.subTest(text=text):
                self.assertEqual(
                    self.check(text, "demo#1", chunks=chunks).reason,
                    "context_mismatch",
                )
        self.assertTrue(
            self.check(
                "what socket size for the bracket bolts", "demo#1", chunks=chunks
            ).ok
        )
        # A number in the heading is not evidence either.
        heading = [
            {
                **chunks[0],
                "section": "Bracket bolts 40 ft-lb",
                "body": "Tighten the bracket bolts.",
            }
        ]
        self.assertEqual(
            self.check("bracket bolt torque", "demo#1", chunks=heading).reason,
            "context_mismatch",
        )

    def test_spec_words_are_numeric_requests(self):
        # front-brake-pads#3's only number is the 14 mm socket size of the slide pin bolts.
        for text in (
            "what's the spec on the front caliper bracket bolts",
            "what are the front caliper bracket bolts set to",
        ):
            with self.subTest(text=text):
                self.assertTrue(gates.request(text, self.chunks, self.vocab).kinds)
                self.assertEqual(
                    self.check(text, "front-brake-pads#3", vehicle=TARN).reason,
                    "context_mismatch",
                )
                self.assertTrue(self.check(text, "front-brake-pads#6", vehicle=TARN).ok)

    def test_doubtful_value_questions_are_numeric(self):
        # When in doubt a request is numeric: the socket-size-only chunk is refused for each.
        for text in (
            "what size are the front caliper bracket bolts",
            "what do the front caliper bracket bolts take",
            "front caliper bracket bolts, what should they be at",
            "what are the front caliper bracket bolts",
            "tell me the front caliper bracket bolt number",
            "how many foot pounds on the front caliper bracket bolts",
        ):
            with self.subTest(text=text):
                self.assertTrue(gates.request(text, self.chunks, self.vocab).kinds)
                with patch.object(gates, "PATRICK_VETO", False):
                    self.assertEqual(
                        self.check(text, "front-brake-pads#3", vehicle=TARN).reason,
                        "context_mismatch",
                    )
        self.assertFalse(
            gates.request(
                "what are the steps for rear brake pads", self.chunks, self.vocab
            ).kinds
        )

    def test_value_clause_names_every_part(self):
        battery = self.by_id["battery-replacement#5"]["body"]
        self.assertIn(
            "terminal nuts to 4 ft-lb and the hold-down nuts to 6 ft-lb", battery
        )
        with patch.object(gates, "PATRICK_VETO", False):
            # "terminal nuts" are not the hold-down nuts, so only the 6 ft-lb clause binds.
            self.assertTrue(
                self.check(
                    "how tight do the hold-down nuts go",
                    "battery-replacement#5",
                    vehicle=TARN,
                ).ok
            )
            self.assertTrue(
                self.check(
                    "what's the torque on the terminal nuts",
                    "battery-replacement#5",
                    vehicle=TARN,
                ).ok
            )
            self.assertTrue(
                self.check(
                    "what's the torque on the upper bolt",
                    "alternator-replacement#5",
                    vehicle=TARN,
                ).ok
            )
        req = gates.request(
            "how tight do the hold-down nuts go", self.chunks, self.vocab
        )
        self.assertEqual(
            (set(req.parts), set(req.literal)), ({"hold", "nut"}, {"down"})
        )
        rows = [("bolt", "Tighten the front slide pin bolts to 25 ft-lb.")]
        for part, clause in rows:
            self.assertEqual(
                gates._counted(
                    clause.lower(),
                    {"caliper", "bracket", part},
                    gates.part_vocabulary(self.vocab, self.chunks),
                    self.vocab,
                ),
                set(),
            )

    def both(self, text, pick, vehicle=None):
        """(shipped result, rule-alone result) for one pick."""
        shipped = self.check(text, pick, vehicle=vehicle)
        with patch.object(gates, "PATRICK_VETO", False):
            alone = self.check(text, pick, vehicle=vehicle)
        return shipped, alone

    def test_unit_after_how_many_is_not_a_count(self):
        for text, kinds in (
            ("how many foot pounds on the oil filter", {"torque"}),
            ("how many newton meters on the drain plug", {"torque"}),
            ("how many ft-lb on the drain plug", {"torque"}),
            ("how many quarts of oil", {"volume"}),
            ("how many bolts hold the skid plate", {"count"}),
        ):
            with self.subTest(text=text):
                self.assertEqual(
                    set(gates.request(text, self.chunks, self.vocab).kinds), kinds
                )
        # "one oil filter" in the parts list is a count, not a torque.
        for result in self.both(
            "how many foot pounds on the oil filter", "oil-change#1", TARN
        ):
            self.assertEqual(result.reason, "context_mismatch")
        self.assertTrue(
            self.both("how many newton meters on the drain plug", "oil-change#3", TARN)[
                1
            ].ok
        )

    def test_take_off_is_an_operation_not_a_spec(self):
        text = "what do i take the old filter off with"
        self.assertFalse(gates.request(text, self.chunks, self.vocab).kinds)
        self.assertTrue(self.both(text, "oil-change#4", TARN)[1].ok)
        for pick in (
            "oil-change#7",
            "shop-waste#5",
        ):  # disposal hazards, quoted word for word
            with self.subTest(pick=pick):
                for result in self.both(text, pick, TARN):
                    self.assertEqual(result.reason, "context_mismatch")
        # With no chip the Larch oil change competes, though it never says "off".
        self.assertEqual(self.both(text, "oil-change#4")[1].reason, "ambiguous_job")
        cable = "which battery cable do i take off first"
        self.assertFalse(gates.request(cable, self.chunks, self.vocab).kinds)
        self.assertTrue(self.both(cable, "battery-replacement#3", TARN)[1].ok)
        for result in self.both(cable, "battery-replacement#6", TARN):
            self.assertEqual(result.reason, "context_mismatch")

    def test_bare_fastener_numbers_never_collapse_to_one_value(self):
        for text, pick in (
            ("what's the torque on the bolt", "alternator-replacement#5"),
            ("what's the torque on the bolts", "alternator-replacement#5"),
            ("how tight do the bolts go", "alternator-replacement#5"),
            ("how tight do the nuts go", "battery-replacement#5"),
            ("what's the torque on the nuts", "battery-replacement#5"),
        ):
            for vehicle in (None, TARN):
                with self.subTest(text=text, vehicle=vehicle):
                    for result in self.both(text, pick, vehicle):
                        self.assertFalse(result.ok)
        # The named fastener selects its own clause in the same sentence.
        for text, pick in (
            ("what's the torque on the upper bolt", "alternator-replacement#5"),
            ("what's the torque on the lower bolt", "alternator-replacement#5"),
            ("how tight do the hold-down nuts go", "battery-replacement#5"),
            ("what's the torque on the terminal nuts", "battery-replacement#5"),
        ):
            with self.subTest(text=text):
                self.assertTrue(self.both(text, pick, TARN)[1].ok)
        self.assertLessEqual({"lower", "hold"}, set(self.vocab.words))

    def test_two_values_for_one_fastener_inside_the_pick(self):
        doc = {
            "doc": "demo",
            "title": "Bracket service",
            "vehicle": TARN,
            "section": "1. Torque",
            "type": "step",
            "synthetic": 1,
            "system": "",
        }
        chunks = [
            {
                **doc,
                "id": "demo#1",
                "body": "Tighten the bracket bolts to 40 ft-lb. "
                "On the second pass tighten the bracket bolts to 45 ft-lb.",
            }
        ]
        for veto in (True, False):
            with self.subTest(veto=veto), patch.object(gates, "PATRICK_VETO", veto):
                result = self.check(
                    "what's the torque on the bracket bolts", "demo#1", chunks=chunks
                )
                self.assertEqual((result.ok, result.reason), (False, "ambiguous_job"))

    def test_whole_job_request_never_binds_a_hazard(self):
        # A hazard pick is quoted alone, so it cannot answer a request for the job's steps.
        with patch.object(gates, "PATRICK_VETO", False):
            self.assertEqual(
                self.check(
                    "walk me through changing the rear pads", "rear-brake-pads#8"
                ).reason,
                "context_mismatch",
            )
            for pick in ("rear-brake-pads#1", "rear-brake-pads#5"):
                with self.subTest(pick=pick):
                    self.assertTrue(
                        self.check("walk me through changing the rear pads", pick).ok
                    )
                    self.assertTrue(
                        self.check("how do i change the rear pads", pick).ok
                    )

    def test_operation_binds_in_the_span(self):
        text = "what do i hang the front caliper from once it's off"
        for pick, ok in (
            ("front-brake-pads#3", True),  # "Hang the caliper from the coil spring"
            ("front-brake-pads#5", False),  # presses the caliper piston
            ("front-brake-pads#6", False),  # refits the caliper
            ("front-brake-pads#10", False),  # why pads wear unevenly
        ):
            with self.subTest(pick=pick):
                self.assertEqual(self.check(text, pick, vehicle=TARN).ok, ok)
        # The part must be in the span with the operation, not only in the title: "Keep sparks
        # and flames away from it" is not about keeping the radio presets.
        radio = "how do i keep the radio stations from getting wiped when i swap the battery"
        self.assertEqual(
            self.check(radio, "battery-replacement#6", vehicle=TARN).reason,
            "context_mismatch",
        )
        with patch.object(gates, "PATRICK_VETO", False):
            self.assertTrue(self.check(radio, "battery-replacement#2", vehicle=TARN).ok)
        # "where does the old oil go": the hot-oil hazard says nothing about where it goes.
        self.assertEqual(
            self.check(
                "where does the old oil go when i'm done", "oil-change#6"
            ).reason,
            "context_mismatch",
        )
        self.assertTrue(
            self.check("where does the old oil go when i'm done", "oil-change#7").ok
        )

    def test_why_needs_background_or_hazard(self):
        with patch.object(gates, "PATRICK_VETO", False):
            self.assertTrue(
                self.check(
                    "why is the crush washer replaced", "oil-change#8", vehicle=TARN
                ).ok
            )
        for pick in ("oil-change#1", "oil-change#3"):
            with self.subTest(pick=pick):
                self.assertEqual(
                    self.check(
                        "why is the crush washer replaced", pick, vehicle=TARN
                    ).reason,
                    "context_mismatch",
                )

    def test_hazard_never_answers_a_numeric_request(self):
        # Backstop 1. shop-waste#5 says "Let oil filters drain for twelve hours" in a clause that
        # names the oil filter; a hazard's number is never a spec, shipped or rule alone.
        for text in (
            "what's the oil filter",
            "what's the tightening spec for the oil filter",
            "how many hours do the oil filters take",
        ):
            for vehicle in (None, TARN, LARCH):
                with self.subTest(text=text, vehicle=vehicle):
                    self.assertTrue(gates.request(text, self.chunks, self.vocab).kinds)
                    for result in self.both(text, "shop-waste#5", vehicle):
                        self.assertEqual(result.reason, "context_mismatch")
        # "what is the <modifier> <part>" is numeric like "what is the <part>": the hot-oil hazard's
        # fifteen minutes is not the drain plug, and the drain step's 30 ft-lb is.
        self.assertTrue(
            gates.request("what is the drain plug", self.chunks, self.vocab).kinds
        )
        for result in self.both("what is the drain plug", "oil-change#6", TARN):
            self.assertEqual(result.reason, "context_mismatch")
        self.assertTrue(self.both("what is the drain plug", "oil-change#3", TARN)[1].ok)
        # A spec word beside an operation still asks for a number: the sparks hazard ("gives off
        # hydrogen") is not the battery's rating, and the Larch overview is not a piston spec.
        for text, pick, vehicle in (
            (
                "what's the rating when i disconnect the battery",
                "battery-replacement#6",
                TARN,
            ),
            (
                "what's the spec when i push the caliper piston",
                "front-brake-pads-larch#1",
                LARCH,
            ),
        ):
            with self.subTest(text=text):
                self.assertTrue(gates.request(text, self.chunks, self.vocab).kinds)
                for result in self.both(text, pick, vehicle):
                    self.assertEqual(result.reason, "context_mismatch")
        # The 12-volt battery in the overview is a rating.
        self.assertEqual(
            self.both(
                "what's the rating when i disconnect the battery",
                "battery-replacement#1",
                TARN,
            )[1].reason,
            "ambiguous_job",  # the alternator job reads the battery's volts too
        )

    def test_disposal_words_need_a_disposal_cue(self):
        # Backstop 2. Without a cue "pour", "go to" and "goes to" are fill or level words: the
        # disposal hazards never answer, and a value question binds the overview's capacity.
        hazards = (
            "oil-change#7",
            "oil-change-larch#7",
            "shop-waste#1",
            "transmission-fluid-service#7",
        )
        for text in (
            "what's the spec when i pour the oil in",
            "what does the oil level go to",
            "what does the oil go to",
            "how do i pour the new oil in",
            "where do i pour the new oil",
        ):
            req = gates.request(text, self.chunks, self.vocab)
            self.assertTrue(req.fill and not req.disposal, text)
            for pick in hazards:
                for vehicle in (None, TARN, LARCH):
                    with self.subTest(text=text, pick=pick, vehicle=vehicle):
                        for result in self.both(text, pick, vehicle):
                            self.assertEqual(result.reason, "context_mismatch")
        for text in (
            "what's the spec when i pour the oil in",
            "what does the oil level go to",
        ):
            with self.subTest(text=text):
                self.assertTrue(self.both(text, "oil-change#1", TARN)[1].ok)
                # The warm-up's "two to three minutes so the oil flows" is no spec.
                for result in self.both(text, "oil-change#2", TARN):
                    self.assertEqual(result.reason, "context_mismatch")
        # ("go", "to") is live again: the drain plug's torque binds with the chip.
        self.assertTrue(
            self.both("what does the drain plug go to", "oil-change#3", TARN)[1].ok
        )
        # The coolant level: the refill step and the overview (6.9 quarts), never the coolant hazards.
        for text in (
            "what does the coolant level go to",
            "what's the setting when i pour the coolant",
        ):
            with self.subTest(text=text):
                for vehicle in (None, TARN):
                    self.assertTrue(
                        self.both(text, "coolant-drain-refill#3", vehicle)[1].ok
                    )
                for pick in ("coolant-drain-refill#7", "shop-waste#2"):
                    for vehicle in (None, TARN, LARCH):
                        for result in self.both(text, pick, vehicle):
                            self.assertEqual(result.reason, "context_mismatch")
        # A plain fill question binds the step that says pour beside the part, and no hazard.
        self.assertTrue(
            self.both(
                "where do i pour the new coolant", "coolant-drain-refill#3", TARN
            )[1].ok
        )
        for result in self.both(
            "where do i pour the new coolant", "coolant-drain-refill#7", TARN
        ):
            self.assertEqual(result.reason, "context_mismatch")
        # With a cue the disposal hazards answer; "go to" is then no spec phrase.
        for text in (
            "where does the used oil go",
            "where does the old oil go when i'm done",
            "what does the old oil go to",
        ):
            req = gates.request(text, self.chunks, self.vocab)
            self.assertTrue(req.disposal and not req.fill and not req.kinds, text)
            for pick in hazards:
                with self.subTest(text=text, pick=pick):
                    self.assertTrue(self.both(text, pick)[0].ok)
        # A disposal span marks its item as waste, and the part must be the sentence's own. The
        # OSHA best-practices hazard says "disposal ... filters" with no waste word; shop-waste#5
        # says "put them in the filter drum" without calling the filters old or used; and the
        # Larch hazard puts the *cartridge* in the filter drum, where "filter" only names the drum.
        for pick in (
            "osha-brake-clutch-asbestos#8",
            "shop-waste#5",
            "oil-change-larch#7",
        ):
            for vehicle in (None, TARN, LARCH):
                with self.subTest(pick=pick, vehicle=vehicle):
                    for result in self.both("where do old filters go", pick, vehicle):
                        self.assertEqual(result.reason, "context_mismatch")
        # The Tarn hazard does say it: "Let old filters drain for twelve hours, then put them in
        # the filter drum."
        self.assertTrue(
            self.both("where do old filters go", "oil-change#7", TARN)[0].ok
        )

    def test_whole_job_duration_comes_from_the_overview(self):
        # Backstop 3. The warm-up's "two to three minutes so the oil flows" never answers how long
        # the oil change takes; the overview's "thirty minutes" does, now that the clause splitter
        # keeps "oil" in the clause with the duration.
        for text in (
            "how long does the oil change take",
            "how long does an oil change take",
            "how long does it take to change the oil",
            "what does the oil change take",
        ):
            with self.subTest(text=text):
                req = gates.request(text, self.chunks, self.vocab)
                self.assertTrue(req.job and "time" in req.kinds)
                for result in self.both(text, "oil-change#2", TARN):
                    self.assertEqual(result.reason, "context_mismatch")
                for result in self.both(text, "oil-change-larch#2", LARCH):
                    self.assertEqual(result.reason, "context_mismatch")
                self.assertTrue(self.both(text, "oil-change#1", TARN)[1].ok)
                self.assertTrue(self.both(text, "oil-change-larch#1", LARCH)[1].ok)
                # With no chip the two vehicles' overviews compete.
                self.assertEqual(
                    self.both(text, "oil-change#1")[1].reason, "ambiguous_job"
                )
        # A bare spec question that names no job binds no duration: "what's the oil filter" is not
        # the thirty minutes of the oil and filter change.
        for result in self.both("what's the oil filter", "oil-change#1", TARN):
            self.assertEqual(result.reason, "context_mismatch")
        # A step duration still answers an explicit "how long" that names no job.
        self.assertTrue(
            self.both(
                "how long do i run the engine so the oil flows", "oil-change#2", TARN
            )[1].ok
        )

    def test_clause_splitter_keeps_a_noun_phrase_together(self):
        self.assertEqual(
            gates.clauses(
                "An engine oil and filter change on the Tarn sedan takes about thirty minutes."
            ),
            [
                "An engine oil and filter change on the Tarn sedan takes about thirty minutes."
            ],
        )
        self.assertEqual(
            gates.clauses(
                "Tighten the terminal nuts to 4 ft-lb and the hold-down nuts to 6 ft-lb."
            ),
            ["Tighten the terminal nuts to 4 ft-lb", "the hold-down nuts to 6 ft-lb."],
        )
        self.assertEqual(
            gates.clauses(
                "Fit a new crush washer and tighten the drain plug to 30 ft-lb."
            ),
            ["Fit a new crush washer", "tighten the drain plug to 30 ft-lb."],
        )
        self.assertEqual(
            len(
                gates.clauses(
                    "Pull out both pads, then refit the caliper; pump the pedal."
                )
            ),
            3,
        )
        # The overview's duration now sits in a clause that names the oil.
        found = {
            (q.kind, q.value, q.unit, "oil" in gates.words(q.clause))
            for q in gates.quantities(
                gates.spans(self.by_id["oil-change#1"]["body"])[0]
            )
        }
        self.assertIn(("time", "thirty", "minutes", True), found)

    def test_job_duration_and_step_duration_do_not_swap(self):
        # D1, the mirror of backstop 3: the overview's "thirty minutes" is the whole job's, so it
        # never answers a question about one step, and nothing in the corpus times the drain.
        for text in (
            "how long should the oil drain",
            "how long do i let the oil drain",
            "how long does the oil need to warm up",
            "how long do i wait for the oil",
            "how long does the oil take",
            "how long does the filter take",
            "how long do i let the old filter drain",
        ):
            with self.subTest(text=text):
                self.assertFalse(gates.request(text, self.chunks, self.vocab).job)
                for pick, vehicle in (
                    ("oil-change#1", TARN),
                    ("oil-change#2", TARN),
                    ("oil-change-larch#1", LARCH),
                    ("oil-change-larch#2", LARCH),
                ):
                    for result in self.both(text, pick, vehicle):
                        self.assertEqual(
                            result.reason, "context_mismatch", (text, pick)
                        )
        # A step's duration binds when the question names what that step times: "Run the engine for
        # two to three minutes so the oil flows."
        run = "how long do i run the oil"
        self.assertIn("run", gates.request(run, self.chunks, self.vocab).anchors)
        self.assertTrue(self.both(run, "oil-change#2", TARN)[1].ok)
        for result in self.both(run, "oil-change#1", TARN):
            self.assertEqual(result.reason, "context_mismatch")
        # The job's own duration still binds a job question, and "flush" names a job too.
        self.assertTrue(
            self.both("how long does the oil change take", "oil-change#1", TARN)[1].ok
        )
        self.assertTrue(
            self.both(
                "how long does the brake fluid flush take", "brake-fluid-flush#1", TARN
            )[1].ok
        )
        self.assertTrue(
            self.both(
                "how long does the battery replacement take",
                "battery-replacement#1",
                TARN,
            )[1].ok
        )
        # "how long does the battery take" names no job, so the overview's twenty minutes is not it.
        for result in self.both(
            "how long does the battery take", "battery-replacement#1", TARN
        ):
            self.assertEqual(result.reason, "context_mismatch")

    def test_job_named_step_duration_never_binds_the_overview(self):
        # A question that names the job and also says what it times ("drain", "run", "cool",
        # "wait") asks for one step's duration, so the overview's whole-job "thirty minutes" is
        # not its answer. It binds the overview only when the job is all it names.
        contexts = ((None, "none"), (TARN, "tarn"), (LARCH, "larch"))
        overviews = ("oil-change#1", "oil-change-larch#1", "alternator-replacement#1")
        # Refused today by neither the shipped gate nor the rule alone with a chip.
        shipped_and_rule = (
            "how long do i let the old filter drain after the oil change",
            "how long should the old filter drain during an oil change",
            "how long does the old filter drain in an oil change",
            "how long do i let the filter drain on the oil change",
        )
        # Refused by the shipped gate only through Patrick's veto; the rule alone answered.
        rule_alone = (
            "how long do i run the engine during the oil change",
            "how long should the oil drain during an oil change",
            "how long should the car cool before an oil change",
            "how long do i wait before the alternator replacement",
        )
        for text in shipped_and_rule + rule_alone:
            req = gates.request(text, self.chunks, self.vocab)
            self.assertTrue(req.job and req.anchors, text)
            for vehicle, label in contexts:
                for pick in overviews:
                    with self.subTest(text=text, context=label, pick=pick):
                        for result in self.both(text, pick, vehicle):
                            self.assertEqual(result.reason, "context_mismatch")
                            self.assertEqual(result.candidates, [])
        # No sentence in the corpus times the filter drain except the hazards, and a hazard never
        # answers a numeric request: every pick in every context is refused.
        for text in shipped_and_rule:
            for vehicle, label in contexts:
                for chunk in self.chunks:
                    with self.subTest(text=text, context=label, pick=chunk["id"]):
                        for result in self.both(text, chunk["id"], vehicle):
                            self.assertFalse(result.ok)
                            self.assertEqual(result.candidates, [])
        # The job alone still binds the overview's duration.
        for text in (
            "how long does the oil change take",
            "how long does an oil change take",
            "how long does it take to change the oil",
        ):
            with self.subTest(text=text):
                self.assertFalse(gates.request(text, self.chunks, self.vocab).anchors)
                self.assertTrue(self.both(text, "oil-change#1", TARN)[1].ok)
                self.assertTrue(self.both(text, "oil-change-larch#1", LARCH)[1].ok)
                none = self.both(text, "oil-change#1")[1]
                self.assertEqual(none.reason, "ambiguous_job")
                self.assertEqual(self.docs(none), {"oil-change", "oil-change-larch"})

    def test_job_duration_names_no_part_outside_the_job(self):
        # A job-duration question names the job and nothing else: a part said apart from the job
        # phrase ("the old filter" beside "the oil change", "the oil" before "an oil change") or a
        # waste word makes it a question about that part, so the overview's whole-job minutes are
        # not its answer, even with no word that says what it times.
        contexts = ((None, "none"), (TARN, "tarn"), (LARCH, "larch"))
        for text in (
            "how long for the old filter on the oil change",
            "how many minutes for the old filter in the oil change",
            "how long does the filter take on the oil change",
            "how long does the new filter take in the oil change",
            "how long does the oil take in an oil change",
            "how long for the old oil in an oil change",
        ):
            req = gates.request(text, self.chunks, self.vocab)
            self.assertTrue(req.job and "time" in req.kinds, text)
            title = gates.words("Engine oil and filter change", self.vocab)
            self.assertFalse(gates._asks_job_duration(req, title), text)
            for vehicle, label in contexts:
                for chunk in self.chunks:
                    with self.subTest(text=text, context=label, pick=chunk["id"]):
                        for result in self.both(text, chunk["id"], vehicle):
                            self.assertFalse(result.ok)
                            self.assertEqual(result.candidates, [])
        # The job phrase may sit either side of the job word, and may carry its own parts.
        for text, pick, vehicle in (
            ("how long does the oil change take", "oil-change#1", TARN),
            ("how long does an oil change take", "oil-change-larch#1", LARCH),
            ("how long does it take to change the oil", "oil-change#1", TARN),
            ("how long does the brake fluid flush take", "brake-fluid-flush#1", TARN),
            (
                "how long does the battery replacement take",
                "battery-replacement#1",
                TARN,
            ),
        ):
            with self.subTest(text=text):
                req = gates.request(text, self.chunks, self.vocab)
                title = gates.words(self.by_id[pick]["title"], self.vocab)
                self.assertTrue(gates._asks_job_duration(req, title), text)
                self.assertTrue(self.both(text, pick, vehicle)[1].ok)

    def test_job_duration_needs_one_job_phrase_naming_the_pick(self):
        # The job's duration binds only when the question holds one job phrase, that phrase
        # names the picked document's job, and nothing else in the question is a part or another
        # job word. A second job word ("change the filter in the oil change") asks about a step
        # of the job, and "time" asks for a duration as "how long" does.
        contexts = ((None, "none"), (TARN, "tarn"), (LARCH, "larch"))
        refused = (
            "how long to swap the filter on the oil change",
            "how long to change the filter in the oil change",
            "how long does it take to change the filter in an oil change",
            "how long to swap the oil filter on an oil change",
            "how long to change the filter on the oil change for the tarn",
            "time for the old filter on the oil change",
            "how long does the oil change filter take",
        )
        self.assertIn(
            "time",
            gates.request(refused[5], self.chunks, self.vocab).kinds,
        )
        for text in refused:
            for vehicle, label in contexts:
                for chunk in self.chunks:
                    with self.subTest(text=text, context=label, pick=chunk["id"]):
                        for result in self.both(text, chunk["id"], vehicle):
                            self.assertFalse(result.ok)
                            self.assertEqual(result.candidates, [])
        # "and" between two vocabulary nouns stays inside the job phrase, as in the overview.
        for text in (
            "how long does the oil and filter change take",
            "how long does the engine oil and filter change take",
            "how long does it take to change the oil filter",
        ):
            with self.subTest(text=text):
                self.assertTrue(self.both(text, "oil-change#1", TARN)[1].ok)
                self.assertTrue(self.both(text, "oil-change-larch#1", LARCH)[1].ok)
                none = self.both(text, "oil-change#1")[1]
                self.assertEqual(none.reason, "ambiguous_job")
                self.assertEqual(self.docs(none), {"oil-change", "oil-change-larch"})
        # The job phrase must name the pick's job: the brake fluid flush is not the battery's.
        for result in self.both(
            "how long does the brake fluid flush take", "battery-replacement#1", TARN
        ):
            self.assertFalse(result.ok)

    def test_where_go_alone_is_a_fill_question(self):
        # W1: "where ... go" is no longer a disposal cue, so a question about new fluid never
        # quotes a disposal hazard. Only a waste word in the question makes it disposal.
        for text, hazards in (
            (
                "where does the new oil go",
                ("oil-change#7", "shop-waste#1", "transmission-fluid-service#7"),
            ),
            ("where does the oil go", ("oil-change#7", "shop-waste#1")),
            (
                "where does the new coolant go",
                ("coolant-drain-refill#7", "shop-waste#2"),
            ),
            (
                "where should the new coolant go",
                ("coolant-drain-refill#7", "shop-waste#2"),
            ),
            (
                "where does the new brake fluid go",
                ("brake-fluid-flush#7", "shop-waste#3"),
            ),
            (
                "where does the new transmission fluid go",
                ("shop-waste#1", "transmission-fluid-service#7"),
            ),
            (
                "where do i put the new oil",
                ("oil-change#7", "shop-waste#1", "shop-waste#5"),
            ),
            (
                "where do i dump the old oil",
                (),
            ),  # a waste word: the disposal hazards are right
        ):
            req = gates.request(text, self.chunks, self.vocab)
            self.assertEqual(req.disposal, bool(req.waste), text)
            for pick in hazards:
                for vehicle in (None, TARN, LARCH):
                    with self.subTest(text=text, pick=pick, vehicle=vehicle):
                        for result in self.both(text, pick, vehicle):
                            self.assertEqual(result.reason, "context_mismatch")
        # The coolant refill step says pour beside the coolant, so the fill question has an answer.
        for text in (
            "where does the new coolant go",
            "where should the new coolant go",
        ):
            self.assertTrue(self.both(text, "coolant-drain-refill#3", TARN)[1].ok)
        # A waste word still reaches the disposal hazards, and the part must be the sentence's own:
        # "Never put it in the used-oil tank" is about brake fluid.
        for text in ("where does the old oil go", "where do i dump the old oil"):
            with self.subTest(text=text):
                self.assertTrue(self.both(text, "oil-change#7", TARN)[0].ok)
                for result in self.both(text, "brake-fluid-flush#7", TARN):
                    self.assertEqual(result.reason, "context_mismatch")

    def test_hazard_needs_a_safety_cue(self):
        # Backstop 4: a question that asks for no number and names no operation quotes a hazard
        # only when it asks about safety. "what is the old filter" quotes none of these.
        filters = (
            "oil-change#6",
            "oil-change#7",
            "shop-waste#5",
            "engine-air-filter#5",
        )
        for text in (
            "what is the old filter",
            "what is the new filter",
            "what is the oil filter",
        ):
            req = gates.request(text, self.chunks, self.vocab)
            self.assertFalse(req.safety, text)
            for pick in filters:
                for vehicle in (None, TARN, LARCH):
                    with self.subTest(text=text, pick=pick, vehicle=vehicle):
                        for result in self.both(text, pick, vehicle):
                            self.assertEqual(result.reason, "context_mismatch")
        # The corpus's genuine hazard questions still work, through a safety word, a permission
        # form, or both.
        for text, pick, vehicle in (
            ("can i blow the brake dust off with air", "front-brake-pads#8", TARN),
            (
                "can i blow brake dust off with compressed air",
                "front-brake-pads#8",
                TARN,
            ),
            ("can i work under the car on just the jack", "front-brake-pads#9", TARN),
            ("is it safe to open the radiator cap hot", "coolant-drain-refill#6", TARN),
            ("what's the hazard when i change the filter", "oil-change#6", TARN),
            (
                "is there any danger when i change the fluid",
                "brake-fluid-flush#6",
                TARN,
            ),
        ):
            with self.subTest(text=text, pick=pick):
                self.assertTrue(
                    gates.request(text, self.chunks, self.vocab).safety, text
                )
                self.assertTrue(self.both(text, pick, vehicle)[0].ok, (text, pick))
        # A quoted hazard carries every operation the question says: "the parking brake is off"
        # does not answer "can i blow the brake dust off".
        for pick in ("rear-brake-pads#8", "rear-brake-shoes#8"):
            with self.subTest(pick=pick):
                for result in self.both("can i blow the brake dust off with air", pick):
                    self.assertEqual(result.reason, "context_mismatch")
        # A disposal hazard also needs a waste word, even for a safety question.
        for result in self.both("is it safe to change the oil", "oil-change#7", TARN):
            self.assertEqual(result.reason, "context_mismatch")
        self.assertTrue(
            self.both("is it safe to change the oil", "oil-change#6", TARN)[0].ok
        )
        # The cues are versioned with the vocabulary.
        self.assertLessEqual({"safe", "hazard", "gloves"}, set(self.vocab.safety))
        self.assertIn(("can", "i"), self.vocab.permissions)
        self.assertIn(self.vocab.safety, (frozenset(self.vocab.safety),))

    def test_verb_words_and_loosening_are_not_values(self):
        # "lower the lift": lower is a verb here, so the alternator's lower bolt is not the part.
        lift = "what's the spec when i lower the lift"
        self.assertNotIn("lower", gates.request(lift, self.chunks, self.vocab).parts)
        for result in self.both(lift, "alternator-replacement#5", TARN):
            self.assertEqual(result.reason, "context_mismatch")
        # Used as a noun it still names the bolt.
        self.assertIn(
            "lower",
            gates.request(
                "what's the torque on the lower bolt", self.chunks, self.vocab
            ).parts,
        )
        self.assertTrue(
            self.both(
                "what's the torque on the lower bolt", "alternator-replacement#5", TARN
            )[1].ok
        )
        # Loosening has no torque: the corpus gives no loosening spec.
        for text in (
            "what's the loosen spec on the drain plug",
            "what value do i loosen the lug nuts to",
            "what's the number when i loosen the lug nuts",
        ):
            with self.subTest(text=text):
                self.assertNotIn(
                    "torque", gates.request(text, self.chunks, self.vocab).kinds
                )
                for pick in ("oil-change#3", "front-brake-pads#7"):
                    for result in self.both(text, pick, TARN):
                        self.assertEqual(result.reason, "context_mismatch")

    def test_job_question_binds_the_jobs_own_document(self):
        # The Friday waste check counts batteries and the pallet hazard names them, but neither is
        # the battery job; nor is the alternator job's "steps 1 and 2 of the battery replacement".
        for text in (
            "how do i replace the battery safely",
            "what's the hazard when i change the battery",
            "is there any danger when i replace the battery",
        ):
            for pick in ("shop-waste#6", "shop-waste#4", "alternator-replacement#2"):
                for vehicle in (None, TARN, LARCH):
                    with self.subTest(text=text, pick=pick, vehicle=vehicle):
                        for result in self.both(text, pick, vehicle):
                            self.assertEqual(result.reason, "context_mismatch")
            self.assertTrue(self.both(text, "battery-replacement#2", TARN)[1].ok)
        # The job's hazards answer a hazard question but never a request for the steps.
        self.assertTrue(
            self.check(
                "what's the hazard when i change the battery", "battery-replacement#6"
            ).ok
        )
        for result in self.both(
            "how do i replace the battery safely", "battery-replacement#6"
        ):
            self.assertEqual(result.reason, "context_mismatch")

    def test_mixed_scope_lug_nuts(self):
        result = self.check("what's the torque on the lug nuts", "front-brake-pads#7")
        self.assertEqual(result.reason, "ambiguous_job")
        self.assertEqual(
            self.docs(result),
            {
                "front-brake-pads",
                "front-brake-pads-larch",
                "rear-brake-pads",
                "rear-brake-shoes",
            },
        )
        vehicles = [c["vehicle"] for c in result.candidates]
        self.assertEqual(set(vehicles), {TARN, LARCH})
        # Two candidates share a vehicle, so a vehicle choice alone cannot settle it.
        self.assertGreater(len(vehicles), len(set(vehicles)))
        tarn = self.check(
            "what's the torque on the lug nuts", "front-brake-pads#7", vehicle=TARN
        )
        self.assertEqual(tarn.reason, "ambiguous_job")
        self.assertEqual(self.docs(tarn), {"front-brake-pads", "rear-brake-pads"})

    def test_hazard_and_whole_job_picks_still_need_evidence(self):
        # Hazard picks skip the competition (they are quoted word for word) but not the binding.
        self.assertTrue(
            self.check(
                "can i blow brake dust off with compressed air", "front-brake-pads#8"
            ).ok
        )
        self.assertEqual(
            self.check(
                "what's the torque for the spark plugs", "oil-change#3", vehicle=TARN
            ).reason,
            "context_mismatch",
        )
        self.assertEqual(
            self.check(
                "how do i replace the timing belt", "alternator-replacement#3"
            ).reason,
            "context_mismatch",
        )


class ReplayTests(unittest.TestCase):
    """Every first_signal case, its gold, its empty-gold rows and every top-k pick, in three contexts."""

    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.dir.cleanup)
        cls.conn, cls.chunks = load_index(cls.dir.name)
        cls.addClassCleanup(cls.conn.close)
        cls.by_id = {c["id"]: c for c in cls.chunks}
        cls.vocab = gates.load_vocab()
        cls.rows = [
            json.loads(line)
            for line in FIXTURE.read_text().splitlines()
            if line.strip()
        ]
        cls.signal = [
            json.loads(line)
            for line in (ROOT / "evals" / "first_signal.jsonl").read_text().splitlines()
            if line.strip()
        ]

    def shortlist(self, row):
        return [
            c["id"]
            for c in retrieve.shortlist(
                self.conn, row["question"], k=12, vehicle=row["vehicle"]
            )
        ]

    def test_fixture_covers_every_case_context_gold_and_pick(self):
        keys = {(r["case"], r["context"], r["pick"]) for r in self.rows}
        self.assertEqual(len(keys), len(self.rows), "duplicate fixture rows")
        cases = {r["case"]: r for r in self.rows}
        for signal in self.signal:
            for context in ("none", "compatible", "conflicting"):
                with self.subTest(case=signal["id"], context=context):
                    rows = [
                        r
                        for r in self.rows
                        if r["case"] == signal["id"] and r["context"] == context
                    ]
                    self.assertTrue(rows)
                    self.assertEqual({r["question"] for r in rows}, {signal["text"]})
                    picks = {r["pick"] for r in rows}
                    shortlist = self.shortlist(rows[0])
                    expected = set(shortlist) | set(signal["gold"])
                    self.assertEqual(picks - {None}, expected)
                    if not expected:
                        self.assertEqual(picks, {None})
        generated = {q["question"] for q in confusers.generate(self.chunks)}
        self.assertTrue(generated)
        self.assertLessEqual(generated, {r["question"] for r in cases.values()})

    def replay(self, field="expect"):
        """(mismatches, loosened, withdrawn) of the current gate against the fixture rows."""
        mismatches, loosened, withdrawn = [], {}, set()
        for row in self.rows:
            if row["pick"] is None:
                continue
            chunk = self.by_id[row["pick"]]
            new = gates.check(
                row["question"], chunk, self.chunks, self.vocab, vehicle=row["vehicle"]
            )
            got = {
                "reason": new.reason,
                "candidates": sorted({c["doc"] for c in new.candidates}),
            }
            expect = row.get(field, row["expect"])
            want = {
                "reason": expect["reason"],
                "candidates": sorted(expect["candidates"]),
            }
            key = (row["case"], row["context"], row["pick"])
            if got != want:
                mismatches.append((*key, want, got))
            for candidate in new.candidates:
                # A candidate is represented by a chunk of its own document that can carry an
                # answer, never a hazard (the evidence spans are checked in GateTests).
                rep = self.by_id[candidate["chunk_id"]]
                self.assertEqual(
                    (rep["doc"], rep["vehicle"]),
                    (candidate["doc"], candidate["vehicle"]),
                )
                self.assertNotEqual(rep["type"], "hazard")
            # No accepted wrong pick, even where the baseline accepted it too.
            if new.ok:
                self.assertEqual(row["mechanic"], "answer", row)
            old = gates_baseline.gate(
                baseline_text(row["question"], row["vehicle"]), chunk, self.chunks
            )
            if old != "ok" and new.ok:
                loosened[key] = old
            if old == "ok" and not new.ok and row["mechanic"] == "answer":
                withdrawn.add(key)
        return mismatches, loosened, withdrawn

    def test_replay_per_case(self):
        for row in self.rows:
            shortlist = self.shortlist(row)
            if row["pick"] is None:
                self.assertEqual(shortlist, [], row)
                self.assertEqual(row["expect"]["reason"], "empty_shortlist")
                continue
            # Shortlist membership is recorded separately from the gate outcome.
            self.assertEqual(row["in_shortlist"], row["pick"] in shortlist, row)
        mismatches, loosened, withdrawn = self.replay()
        self.assertEqual(mismatches, [])
        # A pick the baseline refused may be answered only with an approved row.
        self.assertLessEqual(set(loosened), flip_rows("Approved"))
        # A right answer the baseline gave and the new gates withhold is listed for review.
        self.assertLessEqual(
            withdrawn, flip_rows("Withdrawn answers") | flip_rows("Approved")
        )

    def test_rule_without_veto_and_proposed_flips(self):
        # The rebuilt rule alone must match the hand-written expectations too, and every pick it
        # would answer where Patrick's gates refuse is listed under Proposed, and nothing else is.
        with patch.object(gates, "PATRICK_VETO", False):
            mismatches, loosened, _ = self.replay("unvetoed")
        self.assertEqual(mismatches, [])
        self.assertTrue(loosened)
        self.assertEqual(set(loosened), flip_rows("Proposed"))
        self.assertEqual(flip_rows("Approved"), set())

    def test_planted_errors_are_caught(self):
        # A replay that cannot see a broken rule proves nothing: break each rule in turn and the
        # rows written for it must disagree.
        real_quantities = gates.quantities
        real_request = gates.request

        def sizes_as_lengths(span):
            return [
                gates.Quantity(
                    "length" if q.kind == "size" else q.kind, q.value, q.unit, q.clause
                )
                for q in real_quantities(span)
            ]

        jobs = iter(range(10**6))

        @contextlib.contextmanager
        def every(*patches):
            """One mutation that breaks several rules at once."""
            with contextlib.ExitStack() as stack:
                for mutation in patches:
                    stack.enter_context(mutation)
                yield

        mutations = {
            "s1": patch.object(
                gates, "_sides", lambda span, parts, vocab: set(gates.SIDES)
            ),
            "s2": patch.object(gates, "quantities", sizes_as_lengths),
            "s3": patch.object(
                gates,
                "_counted",
                lambda clause, parts, parts_vocab, vocab: {
                    t
                    for t in (
                        gates.fold(w, vocab) for w in re.findall(r"[a-z0-9]+", clause)
                    )
                    if t in parts
                },
            ),
            "p05": patch.object(
                gates, "_job", lambda title, vocab: frozenset([next(jobs)])
            ),
            "p02": patch.object(
                gates,
                "request",
                lambda text, chunks, vocab: dataclasses.replace(
                    real_request(text, chunks, vocab), operations=frozenset()
                ),
            ),
            # Backstop 1 off: the Larch under-truck hazard's "six tons per pair" answers "what are
            # the jack stands rated".
            "q111": patch.object(
                gates, "_hazard_blocked", lambda chunk, req, vocab: False
            ),
            # Backstop 2 off: every question carries a disposal cue, so "how do i pour the new oil
            # in" binds "Pour used oil into the labelled used-oil tank".
            "q57": patch.object(gates, "DISPOSAL_CUES", gates.DISPOSAL_CUES | {"the"}),
            # Backstop 3 off: the warm-up step's minutes answer the job's duration.
            "q61": patch.object(gates, "_kinds_for", lambda req, chunk: req.kinds),
            # D1, the mirror: the job's overview answers a question about one step. Both halves
            # of the rule are broken, since either one alone still refuses these rows.
            "r01": every(
                patch.object(
                    gates,
                    "_kinds_for",
                    lambda req, chunk: (
                        req.kinds
                        if chunk["type"] == "task"
                        else frozenset(set(req.kinds) - {"time"})
                    ),
                ),
                patch.object(
                    gates, "_times_the_question", lambda req, clause, title: True
                ),
            ),
            # W1 off: "where ... go" counts as a disposal cue again, so a fill question quotes the
            # used-oil hazard.
            "r09": patch.object(
                gates,
                "request",
                lambda text, chunks, vocab: dataclasses.replace(
                    real_request(text, chunks, vocab),
                    disposal=bool(
                        real_request(text, chunks, vocab).operations
                        and re.search(r"\bwhere\b.*\bgo(?:es)?\b", text.lower())
                    )
                    or real_request(text, chunks, vocab).disposal,
                    fill=False,
                    waste=True,
                ),
            ),
            # D2 off: a question that names the job counts as a job-duration question even when
            # it says what it times, so the overview's thirty minutes answers "how long do i let
            # the old filter drain after the oil change".
            "t01": patch.object(
                gates, "_asks_job_duration", lambda req, title: req.job
            ),
            # D3 off: a part said apart from the job phrase, or a waste word, no longer stops a
            # job-named question from taking the overview's minutes ("how long for the old
            # filter on the oil change").
            "t09": patch.object(
                gates,
                "request",
                lambda text, chunks, vocab: dataclasses.replace(
                    real_request(text, chunks, vocab), job_scoped=True, waste=False
                ),
            ),
            # D4 off: a second job word no longer keeps the overview's minutes from "how long to
            # change the filter in the oil change".
            "t16": patch.object(
                gates,
                "request",
                lambda text, chunks, vocab: dataclasses.replace(
                    real_request(text, chunks, vocab),
                    job_words=1,
                    job_scoped=True,
                    job_parts=frozenset({"oil"}),
                ),
            ),
            # D5 off: "time" is no duration request, so "time for the old filter on the oil
            # change" binds the oil change's chunks as a plain question.
            "t20": patch.object(
                gates,
                "request",
                lambda text, chunks, vocab: dataclasses.replace(
                    real_request(text, chunks, vocab),
                    kinds=real_request(text, chunks, vocab).kinds - {"time"},
                ),
            ),
            # Backstop 4 off: every question counts as a safety question, so "how do i swap the
            # oil" quotes the hot-oil and disposal hazards instead of the job's steps.
            "r38": patch.object(
                gates,
                "request",
                lambda text, chunks, vocab: dataclasses.replace(
                    real_request(text, chunks, vocab), safety=True, waste=True
                ),
            ),
        }
        rows = self.rows
        for case, mutation in mutations.items():
            with self.subTest(case=case):
                self.rows = [r for r in rows if r["case"] == case]
                try:
                    with patch.object(gates, "PATRICK_VETO", False), mutation:
                        mismatches, _, _ = self.replay("unvetoed")
                except AssertionError:  # it accepted a wrong pick: caught
                    mismatches = ["accepted a wrong pick"]
                finally:
                    self.rows = rows
                self.assertTrue(
                    mismatches, f"breaking the rule behind {case} went unseen"
                )

    def test_veto_is_patricks_rule(self):
        for row in self.rows:
            if row["pick"] is None:
                continue
            chunk = self.by_id[row["pick"]]
            self.assertEqual(
                gates.patrick(row["question"], chunk, self.chunks, row["vehicle"]),
                gates_baseline.gate(
                    baseline_text(row["question"], row["vehicle"]), chunk, self.chunks
                ),
                (row["case"], row["context"], row["pick"]),
            )

    def test_numeric_rows_carry_their_evidence(self):
        for row in self.rows:
            if not row.get("numeric") or row["expect"]["reason"] not in (
                "ok",
                "ambiguous_job",
            ):
                continue
            with self.subTest(
                case=row["case"], context=row["context"], pick=row["pick"]
            ):
                found = {
                    (q.kind, q.value, q.unit)
                    for sentence in gates.spans(self.by_id[row["pick"]]["body"])
                    for q in gates.quantities(sentence)
                }
                n = row["numeric"]
                self.assertIn((n["quantity"], n["value"], n["unit"]), found)


if __name__ == "__main__":
    unittest.main()
