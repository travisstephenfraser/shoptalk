"""The Proposed gate rows are eligible raw picks, split for review (Codex backend review P2).

`gate-flips.md` lists under `## Proposed` every row the rebuilt rule would answer where Patrick's
gates refuse. Those are gate decisions, not delivered answers, so the list is split three ways:
Disputed (the judgement calls), Refused downstream (the pipeline's whole-job route refuses the pick
after the gate, with the veto off) and Eligible, builder-checked only (everything else). This file
checks that the split is a partition and that Refused downstream is exactly what the pipeline does.

Only the deterministic route is probed. A row that reaches generation depends on the model's draft
(a verbatim quote fails the numerals rule), so it is left to independent labels and the paid smoke.
"""

import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from app import claude, gates, jev
from app.config import load_settings
from app.pipeline import Pipeline
from tests.test_gates import FIXTURE, flip_rows

GROUPS = ("Disputed", "Refused downstream", "Eligible, builder-checked only")


class PickJev:
    """Picks the passage holding `body`, types the question `kind`, and supports every claim."""

    provider = "typesafe"
    model = expected_model = jev.MODEL

    def __init__(self):
        self.body = None
        self.kind = "task"

    def call(self, request, *, budget=None):
        answers = {}
        for name, q in request["questions"].items():
            if q["type"] == "noul":
                answers[name] = {"noul": 0.99}
                continue
            if name == "type":
                choice = self.kind
            elif name == "severity":
                choice = "high"
            else:
                choice = next(
                    (
                        k
                        for k, t in request["state"]["passages"].items()
                        if self.body in t
                    ),
                    "none",
                )
            answers[name] = {
                "choice": choice,
                "probabilities": {k: float(k == choice) for k in q["criteria"]},
            }
        return jev.Reply(answers, self.model, 1, 0, 0.0)


class NoClaude:
    provider = "anthropic"
    model = expected_model = claude.MODEL

    def complete(self, body, *, budget=None):
        raise AssertionError("the whole-job route never generates")


class ProposedRouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.dir.cleanup)
        cls.jev = PickJev()
        cls.pipeline = Pipeline(
            load_settings(environ={}),
            Path(cls.dir.name) / "data",
            clients=lambda: (cls.jev, NoClaude()),
        )
        cls.by_id = {c["id"]: c for c in cls.pipeline.chunks}
        cls.rows = {
            (r["case"], r["context"], r["pick"]): r
            for r in map(json.loads, FIXTURE.read_text().splitlines())
        }
        cls.groups = {g: flip_rows(g, level=3) for g in GROUPS}

    def test_groups_partition_proposed(self):
        proposed = flip_rows("Proposed")
        self.assertTrue(all(self.groups.values()))
        self.assertEqual(set().union(*self.groups.values()), proposed)
        self.assertEqual(sum(len(g) for g in self.groups.values()), len(proposed))

    def test_refused_downstream_is_the_whole_job_route(self):
        # With the veto off and Jev typing the question task (the prompt's own example for "how
        # do I replace front pads?"), the whole-job route refuses exactly these rows after the
        # gate. Disputed rows may also be refused there; they stay listed as disputed.
        self.jev.kind = "task"
        refused = set()
        with patch.object(gates, "PATRICK_VETO", False):
            for key in flip_rows("Proposed"):
                row = self.rows[key]
                self.jev.body = self.by_id[key[2]]["body"]
                response = self.pipeline.ask(
                    row["question"],
                    request_id=str(uuid4()),
                    cancel=threading.Event(),
                    vehicle=row["vehicle"],
                )
                self.assertEqual(response.debug.pick, key[2], key)
                if response.debug.reasons == ["whole_job_context_mismatch"]:
                    refused.add(key)
        self.assertEqual(
            refused - self.groups["Disputed"], self.groups["Refused downstream"]
        )

    def test_planted_route_change_is_caught(self):
        # A probe that cannot see the route proves nothing: let every whole-job request match
        # and the refused set must come out empty.
        self.jev.kind = "task"
        key = sorted(self.groups["Refused downstream"])[0]
        row = self.rows[key]
        self.jev.body = self.by_id[key[2]]["body"]
        with (
            patch.object(gates, "PATRICK_VETO", False),
            patch.object(Pipeline, "_whole_job_matches", lambda *a: True),
        ):
            response = self.pipeline.ask(
                row["question"],
                request_id=str(uuid4()),
                cancel=threading.Event(),
                vehicle=row["vehicle"],
            )
        self.assertNotIn("whole_job_context_mismatch", response.debug.reasons)


if __name__ == "__main__":
    unittest.main()
