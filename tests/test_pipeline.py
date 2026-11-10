import hashlib
import json
import sqlite3
import tempfile
import threading
import time
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from app import checks, claude, db, gates, jev, retrieve
from app.config import load_settings
from app.pipeline import Pipeline
from app.schemas import DebugInfo

DOC = """---
title: Rear brake pad replacement
vehicle: Tarn sedan
---
SYNTHETIC TEST DOCUMENT. All values are invented.
## [task] Overview
Replace the rear brake pads.
## [step] 1. Lift
Lift the rear safely.
## [step] 2. Torque
Tighten rear bracket bolts to 58 ft-lb.
## [hazard] Warning
Keep front wheels chocked.
"""


class FakeJev:
    provider = "typesafe"
    model = expected_model = jev.MODEL

    def __init__(self):
        self.calls = []
        self.support = 0.99
        self.responsive = 0.99
        self.invalid = False
        self.pick = "2. Torque"
        self.title = "Rear brake"
        self.kind = "step"
        self.severity = "medium"
        self.cost = 0.001

    def call(self, request, *, budget=None):
        self.calls.append(request)
        answers = {}
        for name, q in request["questions"].items():
            if q["type"] == "noul":
                answers[name] = {
                    "noul": self.responsive if name == "responsive" else self.support
                }
            else:
                keys = list(q["criteria"])
                choice = (
                    self.kind
                    if name == "type"
                    else self.severity
                    if name == "severity"
                    else next(
                        (
                            k
                            for k, t in request["state"]["passages"].items()
                            if self.pick in t and self.title in t
                        ),
                        "none",
                    )
                )
                answers[name] = {
                    "choice": choice,
                    "probabilities": {k: float(k == choice) for k in keys},
                }
        return jev.Reply(
            answers, "wrong-model" if self.invalid else self.model, 10, 0, self.cost
        )


class FakeClaude:
    provider = "anthropic"
    model = expected_model = claude.MODEL

    def __init__(self):
        self.calls = []
        self.bad = 0
        self.on_call = None
        self.cost = 0.002
        # When set, answer with this sentence and cite exactly its span in the source.
        self.cite = None
        self.answer = None

    def complete(self, body, *, budget=None):
        self.calls.append(body)
        if self.on_call:
            self.on_call()
        text = body["messages"][0]["content"][0]["source"]["data"]
        answer = "Tighten rear bracket bolts to 58 ft-lb."
        start, end = 0, len(text)
        if self.cite is not None:
            start = text.index(self.cite)
            end = start + len(self.cite)
            answer = self.answer or self.cite
        if len(self.calls) <= self.bad:
            answer = "Tighten rear bracket bolts to 99 ft-lb."
        return claude.Completion(
            [
                {
                    "type": "text",
                    "text": answer,
                    "citations": [
                        {
                            "type": "char_location",
                            "document_index": 0,
                            "start_char_index": start,
                            "end_char_index": end,
                            "cited_text": text[start:end],
                        }
                    ],
                }
            ],
            self.model,
            20,
            10,
            self.cost,
        )


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.corpus = self.root / "corpus"
        self.corpus.mkdir()
        (self.corpus / "rear.md").write_text(DOC)
        (self.corpus / "front.md").write_text(
            DOC.replace("Rear", "Front").replace("rear", "front").replace("58", "44")
        )
        self.j, self.c = FakeJev(), FakeClaude()
        self.settings = load_settings(environ={})
        self.pipeline = Pipeline(
            self.settings,
            self.root / "data",
            corpus_dir=self.corpus,
            clients=lambda: (self.j, self.c),
        )
        self.event = threading.Event()

    def ask(self, text="what is the rear bracket bolt torque on the Tarn sedan"):
        return self.pipeline.ask(text, request_id=str(uuid4()), cancel=self.event)

    def test_hazard_does_not_require_unused_generation_credentials(self):
        self.pipeline.clients = None
        self.j.kind = "hazard"
        self.j.pick = "Warning"
        with (
            patch("app.pipeline.make_jev_client", return_value=self.j),
            patch(
                "app.pipeline.make_claude_client",
                side_effect=AssertionError("unused generator"),
            ),
        ):
            result = self.ask("rear brake warning on the Tarn sedan")
        self.assertEqual(result.verdict, "QUOTED")
        self.assertEqual(self.c.calls, [])

    def test_no_candidates_zero_calls_and_one_sanitized_log_row(self):
        result = self.ask("weather zeppelin")
        self.assertEqual(result.verdict, "NONE")
        self.assertEqual(self.j.calls + self.c.calls, [])
        with closing(sqlite3.connect(self.pipeline.paths.logs)) as conn:
            records = conn.execute("select metadata from requests").fetchall()
        self.assertEqual(len(records), 1)
        self.assertNotIn("zeppelin", records[0][0])
        self.assertNotIn("answer", json.loads(records[0][0]))

    def test_clean_two_stage_verification_pass_with_sources_warnings_usage(self):
        result = self.ask()
        self.assertEqual(result.verdict, "PASS")
        self.assertEqual(result.warnings, ["Keep front wheels chocked."])
        self.assertTrue(all(s.synthetic for s in result.sources))
        self.assertEqual(result.citations[0].source_id, "rear#3")
        self.assertEqual(len(self.j.calls), 2)
        self.assertEqual(len(result.usage), 3)

    def test_mid_token_citation_is_blocked_before_semantic_verification(self):
        (self.corpus / "rear.md").write_text(DOC.replace("58 ft-lb", "7.9 ft-lb"))
        self.pipeline = Pipeline(
            self.settings,
            self.root / "data",
            corpus_dir=self.corpus,
            clients=lambda: (self.j, self.c),
        )
        complete = self.c.complete

        def sliced_citation(body, *, budget=None):
            reply = complete(body, budget=budget)
            source = body["messages"][0]["content"][0]["source"]["data"]
            cited = "9 ft-lb"
            start = source.index(cited)
            reply.content[0]["text"] = "Tighten rear bracket bolts to 9 ft-lb."
            reply.content[0]["citations"][0].update(
                start_char_index=start,
                end_char_index=start + len(cited),
                cited_text=cited,
            )
            return reply

        with patch.object(self.c, "complete", side_effect=sliced_citation):
            result = self.ask()
        self.assertEqual(result.verdict, "FAIL")
        self.assertEqual(result.answer, "Tighten rear bracket bolts to 7.9 ft-lb.")
        self.assertEqual(len(self.c.calls), 2)
        self.assertEqual(len(self.j.calls), 1)  # Pick only; no verifier submission.
        self.assertEqual(
            [entry.stage for entry in result.usage], ["pick", "generate", "generate"]
        )
        with closing(sqlite3.connect(self.pipeline.paths.logs)) as connection:
            metadata = json.loads(
                connection.execute("select metadata from requests").fetchone()[0]
            )
        self.assertEqual(
            [entry["reasons"] for entry in metadata["draft_checks"]],
            [["number_or_unit_mismatch"], ["number_or_unit_mismatch"]],
        )

    def test_hazard_and_whole_job_are_exact_quotes_without_generation(self):
        self.j.pick = "Warning"
        self.j.kind = "hazard"
        result = self.ask("rear brake warning for Tarn sedan")
        self.assertEqual(
            (result.verdict, result.answer), ("QUOTED", "Keep front wheels chocked.")
        )
        self.assertEqual(self.c.calls, [])
        self.j.pick = "Overview"
        self.j.kind = "task"
        result = self.ask("how do I replace rear brake pads on the Tarn sedan")
        self.assertEqual(result.verdict, "QUOTED")
        self.assertEqual(
            result.answer,
            "Lift the rear safely.\n\nTighten rear bracket bolts to 58 ft-lb.",
        )
        self.assertEqual([s.chunk_id for s in result.sources], ["rear#2", "rear#3"])
        self.assertEqual(self.c.calls, [])

    def test_whole_job_refuses_unrecognized_components_and_vehicles(self):
        self.j.pick = "Overview"
        self.j.kind = "task"
        for question in (
            "how do I replace rear brake hose on the Tarn sedan",
            "how do I replace rear brake pads on the Toyota Corolla",
            "how do I replace rear brake lines on the Tarn sedan",
            "how do I replace rear brake master cylinder on the Tarn sedan",
            "how do I replace rear brake pads and hose on the Tarn sedan",
            "walk me through rear brake cable replacement on the Tarn sedan",
            "how do I replace rear brake pads on the Honda Civic",
        ):
            with self.subTest(question=question):
                result = self.ask(question)
                self.assertEqual(result.verdict, "NONE")
                self.assertEqual(result.answer, "")
                self.assertEqual(result.sources, [])
        self.assertEqual(self.c.calls, [])

    def test_whole_job_requires_positive_selected_job_binding(self):
        self.j.pick = "Overview"
        self.j.kind = "task"
        self.assertEqual(
            self.ask(
                "walk me through rear brake replacement on the Tarn sedan"
            ).verdict,
            "NONE",
        )
        for question in (
            "how do I replace rear brake pads on the Tarn sedan",
            "walk me through the rear brake pad replacement procedure on the Tarn sedan",
            "what are the steps for rear brake pads",
        ):
            with self.subTest(question=question):
                result = self.ask(question)
                self.assertEqual(result.verdict, "QUOTED")
                self.assertEqual(
                    [s.chunk_id for s in result.sources], ["rear#2", "rear#3"]
                )
        self.assertEqual(self.c.calls, [])

    def test_detail_question_misclassified_task_does_not_expand_into_whole_job(self):
        self.j.kind = "task"
        result = self.ask("how do I torque rear bracket bolts on the Tarn sedan")
        self.assertNotEqual(result.verdict, "QUOTED")
        self.assertEqual(len(self.c.calls), 1)

    def test_wrong_side_vehicle_and_ambiguous_job_refuse(self):
        for text in (
            "front bracket torque on Tarn sedan",
            "rear bracket torque on Larch pickup",
            "how do I replace brake pads on Tarn sedan",
        ):
            self.assertEqual(self.ask(text).verdict, "NONE", text)
        self.assertEqual(self.c.calls, [])

    def logged_reasons(self):
        with closing(sqlite3.connect(self.pipeline.paths.logs)) as connection:
            rows = connection.execute("select metadata from requests").fetchall()
        return json.loads(rows[-1][0])["reasons"]

    def gate(self, text, pick="rear#3"):
        chunk = next(c for c in self.pipeline.chunks if c["id"] == pick)
        return gates.check(text, chunk, self.pipeline.chunks, self.pipeline.gate_vocab)

    def test_ambiguous_detail_without_side_refuses_as_ambiguous(self):
        text = "bracket bolt torque on the Tarn sedan"
        result = self.gate(text)
        self.assertEqual(result.reason, "ambiguous_job")
        self.assertEqual({c["doc"] for c in result.candidates}, {"front", "rear"})
        self.assertEqual(self.ask(text).verdict, "NONE")
        self.assertEqual(self.logged_reasons(), ["ambiguous_job"])
        self.assertEqual(self.c.calls, [])

    def test_wrong_part_refuses_as_context_mismatch(self):
        text = "rear battery terminal torque on the Tarn sedan"
        result = self.gate(text)
        self.assertEqual((result.reason, result.candidates), ("context_mismatch", []))
        self.assertEqual(self.ask(text).verdict, "NONE")
        self.assertEqual(self.logged_reasons(), ["context_mismatch"])
        self.assertEqual(self.c.calls, [])

    def test_reasons_in_debug(self):
        # The two Task 4 split cases, read through the response's debug block, not only the log.
        result = self.ask("bracket bolt torque on the Tarn sedan")
        self.assertEqual(result.verdict, "NONE")
        self.assertEqual(result.debug.reasons, ["ambiguous_job"])
        self.assertEqual({c.doc for c in result.candidates}, {"front", "rear"})
        self.assertEqual(result.debug.pick, "rear#3")
        result = self.ask("rear battery terminal torque on the Tarn sedan")
        self.assertEqual(result.verdict, "NONE")
        self.assertEqual(result.debug.reasons, ["context_mismatch"])
        self.assertEqual(result.candidates, [])
        self.assertEqual(self.c.calls, [])

    def severity_of_request(self, request):
        return set(request["questions"]["severity"]["criteria"])

    def test_severity_reported(self):
        for chosen in ("high", "medium", "low"):
            self.j.severity = chosen
            result = self.ask()
            self.assertEqual((result.verdict, result.severity), ("PASS", chosen))
        self.assertEqual(
            self.severity_of_request(self.j.calls[0]), {"high", "medium", "low"}
        )
        self.j.severity = "low"
        self.j.kind, self.j.pick = "hazard", "Warning"
        self.assertEqual(
            self.ask("rear brake warning on the Tarn sedan").severity, "low"
        )

    def test_severity_high_on_error(self):
        self.j.severity = "low"
        self.j.invalid = True
        result = self.ask()
        self.assertEqual((result.verdict, result.severity), ("ERROR", "high"))
        self.j.invalid = False
        self.j.support = float("nan")
        result = self.ask()
        self.assertEqual((result.verdict, result.severity), ("ERROR", "high"))

    def test_severity_high_on_malformed_severity_reply(self):
        self.j.severity = "low"
        call = self.j.call

        def malformed(request, *, budget=None):
            reply = call(request, budget=budget)
            reply.answers["severity"]["choice"] = ["low"]
            return reply

        with patch.object(self.j, "call", side_effect=malformed):
            result = self.ask()
        self.assertEqual((result.verdict, result.severity), ("ERROR", "high"))

    def test_severity_high_on_free_none(self):
        result = self.ask("weather zeppelin")
        self.assertEqual((result.verdict, result.severity), ("NONE", "high"))
        self.assertEqual(self.j.calls, [])

    def test_severity_high_on_cancel_after_low_pick(self):
        self.j.severity = "low"
        self.c.on_call = self.event.set
        result = self.ask()
        self.assertEqual(len(self.j.calls), 1)
        self.assertTrue(result.cancelled)
        self.assertEqual((result.verdict, result.severity), ("ERROR", "high"))

    def test_late_claude_error_keeps_high(self):
        self.j.severity = "low"
        with patch.object(self.c, "complete", side_effect=claude.Failed("late")):
            result = self.ask()
        self.assertEqual(len(self.j.calls), 1)
        self.assertEqual((result.verdict, result.severity), ("ERROR", "high"))

    def test_production_entry_points_send_severity(self):
        from app.prompts import load_pick
        from app.services import RealServices

        settings = load_settings(environ={})
        self.assertEqual(settings.defaults["prompts"]["pick"], "ask-v2.json")
        prompt, pick_hash = load_pick(settings)
        self.assertEqual(prompt["version"], "ask-v2")
        self.assertEqual(
            pick_hash,
            hashlib.sha256(
                (
                    Path(__file__).resolve().parent.parent / "prompts/ask-v2.json"
                ).read_bytes()
            ).hexdigest(),
        )
        # The sidecar composition, as __main__ builds it: RealServices(settings, data_dir,
        # model_path) constructs its own Pipeline over the bundled corpus; only the Jev client
        # factory is replaced by a fake.
        jev_fake = FakeJev()
        with patch("app.pipeline.make_jev_client", return_value=jev_fake):
            services = RealServices(
                settings, self.root / "sidecar", None, transcriber=object()
            )
            self.assertIsNone(services.pipeline.clients)
            self.assert_sends_severity(
                services.pipeline,
                jev_fake,
                services.ask,
                "rear brake pad bracket torque",
            )

    def test_web_entry_point_sends_severity(self):
        """The web composition, as `python -m app.web` builds it: one Pipeline with the board,
        injected into RealServices, asked through the authenticated /api/ask route."""
        from fastapi.testclient import TestClient

        from app import web
        from app.board import SqliteBoardStore
        from app.schemas import AskResponse

        static = self.root / "static"
        (static / "assets").mkdir(parents=True)
        (static / "index.html").write_text("<html><head></head><body></body></html>")
        settings = self.root / "settings.env"
        settings.write_text("")
        settings.chmod(0o600)
        args = web.parse_args(
            [
                "--mode",
                "team",
                "--data-dir",
                str(self.root / "web-data"),
                "--settings",
                str(settings),
                "--roster",
                str(Path(__file__).resolve().parent.parent / "roster.example.json"),
                "--static",
                str(static),
            ]
        )
        jev_fake = FakeJev()
        with patch("app.pipeline.make_jev_client", return_value=jev_fake):
            built = web.launch(args, {})
            self.addCleanup(built.services.close)
            pipeline = built.services.pipeline
            self.assertIsInstance(pipeline.board, SqliteBoardStore)
            self.assertIs(pipeline.board, built.board)
            self.assertIsNone(pipeline.clients)
            token = built.settings.session_token.get_secret_value()
            client = TestClient(built.app, base_url=f"http://127.0.0.1:{built.port}")
            self.addCleanup(client.close)

            def ask(text, *, request_id, cancel):
                response = client.post(
                    "/api/ask",
                    headers={"Authorization": f"Bearer {token}", "X-ShopTalk": "1"},
                    json={"request_id": request_id, "text": text},
                )
                return AskResponse.model_validate(response.json())

            self.assert_sends_severity(
                pipeline, jev_fake, ask, "rear brake pad bracket torque"
            )

    def assert_sends_severity(self, pipeline, fake, ask, text):
        result = ask(
            text,
            request_id=str(uuid4()),
            cancel=threading.Event(),
        )
        self.assertTrue(fake.calls, "no Jev request was sent")
        self.assertEqual(result.severity, "medium")
        request = fake.calls[0]
        self.assertEqual(
            list(request["questions"]),
            ["type", "passage", "answerable", "severity"],
        )
        self.assertEqual(request["model"], fake.model)
        self.assertEqual(pipeline.pick_prompt["version"], "ask-v2")
        # The recorded identity derives from the actual prompt, gates, config and profile.
        with closing(sqlite3.connect(pipeline.paths.logs)) as conn:
            logged = json.loads(
                conn.execute("select metadata from requests").fetchone()[0]
            )
        expected = hashlib.sha256(
            (
                json.dumps(pipeline.pick_prompt, sort_keys=True)
                + pipeline.answer_prompt
                + json.dumps(pipeline.verify_prompt, sort_keys=True)
                + pipeline.gate_vocab.text
            ).encode()
        ).hexdigest()
        self.assertEqual(logged["prompt_hash"], expected)
        self.assertEqual(logged["config_hash"], pipeline.settings.config_hash)
        settings = pipeline.settings
        self.assertEqual(settings.defaults["retrieval"]["shape"], "state")
        self.assertEqual(
            settings.defaults["profiles"]["jev"][settings.jev_provider][
                "requested_model"
            ],
            "jev-1.13.0",
        )

    def test_historical_config_v1_still_serves_first_signal_prompt(self):
        from app.prompts import load_pick

        old = load_settings(environ={}, config_name="config-v1.json")
        prompt, _ = load_pick(old)
        self.assertEqual(prompt["version"], "ask-v1")
        self.assertNotIn("severity", prompt)
        pipeline = Pipeline(
            old,
            self.root / "old",
            corpus_dir=self.corpus,
            clients=lambda: (self.j, self.c),
        )
        self.assertEqual(self.ask_with(pipeline).severity, "high")
        self.assertNotIn("severity", self.j.calls[-1]["questions"])

    def ask_with(self, pipeline):
        return pipeline.ask(
            "what is the rear bracket bolt torque on the Tarn sedan",
            request_id=str(uuid4()),
            cancel=self.event,
        )

    def test_prompt_hash_covers_gate_vocabulary(self):
        expected = hashlib.sha256(
            (
                json.dumps(self.pipeline.pick_prompt, sort_keys=True)
                + self.pipeline.answer_prompt
                + json.dumps(self.pipeline.verify_prompt, sort_keys=True)
                + self.pipeline.gate_vocab.text
            ).encode()
        ).hexdigest()
        self.assertEqual(self.pipeline.prompt_hash, expected)
        self.assertIn("left", self.pipeline.gate_vocab.words)

    def test_answer_number_must_sit_beside_the_question_part(self):
        # Let the draft through the context gate to show the verifier's own binding check: the
        # cited sentence holds 58 ft-lb, but for the bracket bolts, not the slide pins asked about.
        with patch.object(
            gates, "check", return_value=gates.GateResult(True, "ok", [])
        ):
            result = self.ask("what is the rear slide pin torque on the Tarn sedan")
        self.assertNotIn(result.verdict, ("PASS", "RERUN_PASS"))
        self.assertIn("number_not_bound", self.logged_reasons())
        self.assertEqual(len(self.c.calls), 2)

    def test_spelled_teen_drafts_block_before_verification(self):
        original = self.c.complete
        for teen in (
            "thirteen",
            "fourteen",
            "fifteen",
            "sixteen",
            "seventeen",
            "eighteen",
            "nineteen",
        ):
            with self.subTest(teen=teen):
                self.j.calls.clear()
                self.c.calls.clear()

                def teen_draft(body, *, budget=None, teen=teen):
                    completion = original(body, budget=budget)
                    completion.content[0]["text"] = (
                        f"Tighten rear bracket bolts to {teen} ft-lb."
                    )
                    return completion

                with patch.object(self.c, "complete", side_effect=teen_draft):
                    result = self.ask()
                self.assertEqual(result.verdict, "FAIL")
                self.assertEqual(len(self.j.calls), 1)
                self.assertEqual(len(self.c.calls), 2)
                self.assertNotIn(teen, result.answer)

    def test_support_below_boundary_falls_back_to_unconfirmed_quote(self):
        self.j.support = 0.8999
        self.assertEqual(self.ask().verdict, "FAIL")
        self.assertEqual(len(self.c.calls), 2)

    def test_failed_submitted_stage_keeps_unknown_cost_not_empty_zero(self):
        def fail(_request, *, budget=None):
            raise jev.Fatal("sanitized")

        with patch.object(self.j, "call", side_effect=fail):
            result = self.ask()
        self.assertEqual(result.verdict, "ERROR")
        self.assertEqual(len(result.usage), 1)
        self.assertIsNone(result.usage[0].cost_usd)

    def test_required_generation_failure_preserves_known_billing_and_is_error_not_fallback(
        self,
    ):
        def fail(body, *, budget=None):
            raise claude.Failed(
                "sanitized",
                completion=claude.Completion([], claude.MODEL, 33, 4, 0.004),
            )

        with patch.object(self.c, "complete", side_effect=fail):
            result = self.ask()
        self.assertEqual(result.verdict, "ERROR")
        self.assertEqual(result.answer, "")
        self.assertEqual(result.usage[-1].cost_usd, 0.004)

    def test_one_regeneration_and_second_failure_fallback(self):
        self.c.bad = 1
        self.assertEqual(self.ask().verdict, "RERUN_PASS")
        self.c.calls = []
        self.c.bad = 2
        result = self.ask()
        self.assertEqual(result.verdict, "FAIL")
        self.assertEqual(result.answer, "Tighten rear bracket bolts to 58 ft-lb.")
        self.assertNotIn("99", result.answer)
        self.c.calls = []
        self.c.bad = 0
        self.j.responsive = 0.89
        self.assertEqual(self.ask().verdict, "NONE")

    def test_second_failure_does_not_reuse_prior_drafts_responsiveness(self):
        self.j.responsive = 0.8

        def second_invalid():
            if len(self.c.calls) == 2:
                self.c.bad = 2

        self.c.on_call = second_invalid
        result = self.ask()
        self.assertEqual(result.verdict, "FAIL")
        self.assertEqual(result.answer, "Tighten rear bracket bolts to 58 ft-lb.")

    def test_probability_boundary_invalid_reply_and_timeout_are_not_success(self):
        self.j.support = 0.9
        self.j.responsive = 0.9
        self.assertEqual(self.ask().verdict, "PASS")
        self.j.support = float("nan")
        self.assertEqual(self.ask().verdict, "ERROR")
        self.j.support = 0.99
        self.j.invalid = True
        self.assertEqual(self.ask().verdict, "ERROR")
        self.assertEqual(len(self.c.calls), 1)

    def test_cancel_before_and_during_response_suppresses_next_stage_preserves_known_usage(
        self,
    ):
        self.event.set()
        result = self.ask()
        self.assertTrue(result.cancelled)
        self.assertEqual(self.j.calls + self.c.calls, [])
        self.event.clear()
        self.c.on_call = self.event.set
        result = self.ask()
        self.assertEqual(result.verdict, "ERROR")
        self.assertTrue(result.cancelled)
        self.assertEqual(len(self.j.calls), 1)
        self.assertEqual(result.usage[-1].cost_usd, 0.002)

    def test_deadline_caps_delayed_call_and_never_runs_verifier(self):
        self.settings.defaults["budgets_seconds"]["text_total"] = 0.04
        self.c.on_call = lambda: time.sleep(0.15)
        started = time.monotonic()
        result = self.ask()
        self.assertLess(time.monotonic() - started, 0.12)
        self.assertEqual(result.verdict, "ERROR")
        self.assertEqual(len(self.j.calls), 1)

    def test_decimal_fragments_block_before_verification(self):
        (self.corpus / "rear.md").write_text(DOC.replace("58 ft-lb", "7.9 ft-lb"))
        self.pipeline = Pipeline(
            self.settings,
            self.root / "decimal-data",
            corpus_dir=self.corpus,
            clients=lambda: (self.j, self.c),
        )
        original = self.c.complete

        def draft(body, *, budget=None):
            completion = original(body, budget=budget)
            completion.content[0]["text"] = "Tighten rear bracket bolts to 9 ft-lb."
            return completion

        with patch.object(self.c, "complete", side_effect=draft):
            result = self.ask()
        self.assertEqual(result.verdict, "FAIL")
        self.assertEqual(len(self.j.calls), 1)

    def test_additive_citation_metadata_is_not_a_wire_field(self):
        original = self.c.complete

        def draft(body, *, budget=None):
            completion = original(body, budget=budget)
            completion.content[0]["citations"][0]["file_id"] = None
            return completion

        with patch.object(self.c, "complete", side_effect=draft):
            result = self.ask()
        self.assertEqual(result.verdict, "PASS")
        self.assertNotIn("file_id", result.citations[0].model_dump())

    def test_hazard_classification_does_not_bypass_side_ambiguity(self):
        self.j.kind = "hazard"
        result = self.ask(
            "Is it dangerous to overtighten bracket bolts on the Tarn sedan?"
        )
        self.assertEqual(result.verdict, "NONE")
        self.assertEqual(result.sources, [])
        self.assertEqual(self.c.calls, [])

    def test_generic_vehicle_words_do_not_override_actual_context(self):
        self.pipeline.chunks.append(
            {**self.pipeline.chunks[0], "vehicle": "all vehicles"}
        )
        self.j.kind, self.j.pick = "task", "Overview"
        self.assertEqual(
            self.ask(
                "Walk me through all the steps to replace rear brake pads"
            ).verdict,
            "QUOTED",
        )
        self.j.kind, self.j.pick = "step", "2. Torque"
        for vehicle in ("the sedan", "my sedan", "Tarn sedan"):
            self.assertEqual(
                self.ask("rear bracket torque on " + vehicle).verdict, "PASS"
            )
        chunk = {**self.pipeline.chunks[0], "vehicle": "all vehicles", "type": "hazard"}
        chunks = self.pipeline.chunks + [chunk]
        vocab = self.pipeline.gate_vocab
        self.assertTrue(
            gates.check("brake warning on the Tarn sedan", chunk, chunks, vocab).ok
        )
        self.assertEqual(self.pipeline.chunks[-2]["id"], "rear#4")
        self.assertEqual(
            gates.check(
                "rear bracket torque on Larch pickup",
                self.pipeline.chunks[-2],
                chunks,
                vocab,
            ).reason,
            "context_mismatch",
        )

    def test_literal_valid_generation_none_is_not_failed_quote(self):
        with patch.object(
            self.c,
            "complete",
            return_value=claude.Completion(
                [{"type": "text", "text": "NONE"}], claude.MODEL, 20, 4, 0.002
            ),
        ):
            result = self.ask()
        self.assertEqual(result.verdict, "NONE")
        self.assertEqual(result.sources, [])
        self.assertEqual(len(self.j.calls), 1)
        self.assertEqual(result.usage[-1].cost_usd, 0.002)
        for content in (
            [{"type": "text", "text": "NONE"}, {"type": "tool_use", "text": ""}],
            [{"type": "text", "text": "NONE", "citations": [{"type": "invalid"}]}],
        ):
            with patch.object(
                self.c,
                "complete",
                return_value=claude.Completion(content, claude.MODEL),
            ):
                self.assertNotEqual(self.ask().verdict, "NONE")

    def test_all_jev_attempts_retained_on_invalid_or_stopped_second_attempt(self):
        for failure in ("invalid", "stopped"):
            with self.subTest(failure=failure):
                client = jev.Client("local-fixture-only")
                count = []

                def once(_request, *, timeout=None, count=count, failure=failure):
                    count.append(1)
                    if len(count) == 1:
                        raise jev.Temporary("temporary fixture")
                    if failure == "invalid":
                        raise jev.Invalid("invalid fixture")
                    self.event.set()
                    from app.operations import Stopped

                    raise Stopped(True)

                with patch.object(client, "_once", side_effect=once):
                    self.pipeline.clients = lambda client=client: (client, self.c)
                    result = self.ask()
                self.event.clear()
                self.assertEqual(result.verdict, "ERROR")
                self.assertEqual(len(count), 2)
                self.assertEqual(len(result.usage), 2)
                self.assertTrue(all(u.cost_usd is None for u in result.usage))

    def test_parser_schema_identity_invalidates_only_owned_index(self):
        from app import db

        self.ask("weather zeppelin")
        logs = self.pipeline.paths.logs.read_bytes()
        unrelated = self.pipeline.paths.root / "unrelated.db"
        unrelated.write_bytes(b"preserve unrelated database")
        chunk_ids = [c["id"] for c in self.pipeline.chunks]

        def reopen():
            return Pipeline(
                self.settings,
                self.pipeline.paths.root,
                corpus_dir=self.corpus,
                clients=lambda: (self.j, self.c),
            )

        with patch.object(db, "ingest", wraps=db.ingest) as ingest:
            reopen()
            self.assertEqual(ingest.call_count, 0)
        for version in (None, "stale-parser-schema"):
            with closing(sqlite3.connect(self.pipeline.paths.index)) as conn, conn:
                conn.execute("drop table corpus_identity")
                if version is None:
                    conn.execute("create table corpus_identity (hash text)")
                    conn.execute(
                        "insert into corpus_identity values (?)",
                        (self.pipeline.corpus_hash,),
                    )
                else:
                    conn.execute(
                        "create table corpus_identity (hash text, version text)"
                    )
                    conn.execute(
                        "insert into corpus_identity values (?, ?)",
                        (self.pipeline.corpus_hash, version),
                    )
            with patch.object(db, "ingest", wraps=db.ingest) as ingest:
                rebuilt = reopen()
                self.assertEqual(ingest.call_count, 1)
            self.assertEqual([c["id"] for c in rebuilt.chunks], chunk_ids)
            self.assertEqual(self.pipeline.paths.logs.read_bytes(), logs)
            self.assertEqual(unrelated.read_bytes(), b"preserve unrelated database")
            with closing(sqlite3.connect(self.pipeline.paths.index)) as conn:
                identity = conn.execute(
                    "select hash, version from corpus_identity"
                ).fetchone()
            self.assertEqual(identity, (self.pipeline.corpus_hash, db.INDEX_VERSION))
        with (
            patch.object(db, "INDEX_VERSION", "parser-2/schema-1", create=True),
            patch.object(db, "ingest", wraps=db.ingest) as ingest,
        ):
            self.assertEqual([c["id"] for c in reopen().chunks], chunk_ids)
            self.assertEqual(ingest.call_count, 1)

    def test_loopback_temporary_then_malformed_reply_retains_both_attempts(self):
        from tests.test_jev import FixtureServer, Handler

        server = FixtureServer(("127.0.0.1", 0), Handler)
        server.seen, server.replies, server.delays = [], ((503, {}), (200, [])), {}
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        client = jev.Client(
            "loopback-only", url=f"http://127.0.0.1:{server.server_port}"
        )
        self.pipeline.clients = lambda: (client, self.c)
        result = self.ask()
        self.assertEqual(result.verdict, "ERROR")
        self.assertEqual(len(server.seen), 2)
        self.assertEqual(
            [u.stage for u in result.usage], ["pick", "pick_prior_attempt"]
        )
        self.assertTrue(all(u.cost_usd is None for u in result.usage))
        self.assertEqual(self.c.calls, [])


FRONT_TARN = "Tarn sedan | Front brake pad replacement"
BRACKET = "how tight do the front caliper bracket bolts go"
BRACKET_SENTENCE = "Tighten the front caliper bracket bolts to 79 ft-lb."


class ContextPipelineTests(unittest.TestCase):
    """Vehicle and job context, candidates, provenance and debug, on the bundled corpus.

    Every value in `corpus/` is invented.
    """

    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.settings = load_settings(environ={})

    def setUp(self):
        self.j, self.c = FakeJev(), FakeClaude()
        self.j.title, self.j.pick = FRONT_TARN, "5. Fit new pads and torque"
        self.c.cite = BRACKET_SENTENCE
        self.event = threading.Event()
        self.pipeline = Pipeline(
            self.settings, Path(self.temp.name), clients=lambda: (self.j, self.c)
        )
        self.by_id = {c["id"]: c for c in self.pipeline.chunks}

    def ask(self, text=BRACKET, **context):
        return self.pipeline.ask(
            text, request_id=str(uuid4()), cancel=self.event, **context
        )

    def logged(self):
        with closing(sqlite3.connect(self.pipeline.paths.logs)) as conn:
            rows = conn.execute("select metadata from requests").fetchall()
        return [json.loads(r[0]) for r in rows]

    def test_ambiguous_returns_candidates_and_no_claude(self):
        result = self.ask()
        self.assertEqual(result.verdict, "NONE")
        self.assertEqual(
            {c.doc for c in result.candidates},
            {"front-brake-pads", "front-brake-pads-larch"},
        )
        for candidate in result.candidates:
            chunk = self.by_id[candidate.chunk_id]
            self.assertEqual(
                (chunk["doc"], chunk["vehicle"], chunk["title"], chunk["section"]),
                (candidate.doc, candidate.vehicle, candidate.title, candidate.section),
            )
            self.assertNotEqual(chunk["type"], "hazard")
        self.assertEqual(
            (result.answer, result.sources, result.citations), ("", [], [])
        )
        self.assertEqual(len(self.j.calls), 1)
        self.assertEqual(self.c.calls, [])
        self.assertEqual(result.debug.reasons, ["ambiguous_job"])
        self.assertEqual(result.debug.pick, "front-brake-pads#6")
        self.assertIsNone(result.board)

    def test_vetoed_ambiguity_is_plain_none(self):
        # Patrick's veto refuses with his reason and no candidates, so no chooser exists: the
        # response is a plain NONE whose reason stays in debug.
        text = "what's the torque on the front slide pin bolts"
        gate = gates.check(
            text,
            self.by_id["front-brake-pads#6"],
            self.pipeline.chunks,
            self.pipeline.gate_vocab,
            vehicle="Tarn sedan",
        )
        self.assertEqual((gate.reason, gate.candidates), ("ambiguous_job", []))
        result = self.ask(text, vehicle="Tarn sedan")
        self.assertEqual(result.verdict, "NONE")
        self.assertEqual(result.candidates, [])
        self.assertEqual(result.debug.reasons, ["ambiguous_job"])
        self.assertEqual(self.c.calls, [])

    def test_vehicle_set_answers(self):
        result = self.ask(vehicle="Tarn sedan")
        self.assertEqual(result.verdict, "PASS")
        self.assertEqual(result.answer, BRACKET_SENTENCE)
        self.assertEqual([s.chunk_id for s in result.sources], ["front-brake-pads#6"])
        self.assertEqual(result.candidates, [])
        self.assertEqual(len(self.c.calls), 1)
        self.assertEqual(result.debug.reasons, [])

    def test_cited_number_keeps_its_side_and_vehicle(self):
        # Codex backend review P1: a draft citing the front-bracket sentence passed with an
        # accepting verifier while it gave the 79 ft-lb to the rear bracket or the Larch pickup.
        for draft in (
            "Tighten the rear caliper bracket bolts to 79 ft-lb.",
            "Tighten the Larch pickup front caliper bracket bolts to 79 ft-lb.",
            "On the Larch, tighten the front caliper bracket bolts to 79 ft-lb.",
        ):
            with self.subTest(draft=draft):
                self.c.answer, self.c.calls = draft, []
                result = self.ask(vehicle="Tarn sedan")
                self.assertNotIn(result.verdict, ("PASS", "RERUN_PASS"))
                self.assertIn("number_not_bound", result.debug.reasons)
        # The cited side and vehicle still bind.
        for draft in (
            BRACKET_SENTENCE,
            "On the Tarn sedan, tighten the front caliper bracket bolts to 79 ft-lb.",
        ):
            with self.subTest(draft=draft):
                self.c.answer, self.c.calls = draft, []
                self.assertEqual(self.ask(vehicle="Tarn sedan").verdict, "PASS")

    def test_model_hazard_label_never_quotes_a_step(self):
        # Codex backend review P1: Jev's type=hazard on a step pick quoted the whole step, slide-pin
        # torque included, with no generation. Only a corpus hazard chunk takes the safety quote.
        self.j.kind = "hazard"
        result = self.ask(vehicle="Tarn sedan")
        self.assertEqual(result.verdict, "NONE")
        self.assertEqual(result.debug.reasons, ["hazard_type_mismatch"])
        self.assertEqual((result.answer, result.sources), ("", []))
        self.assertEqual(self.c.calls, [])

    def test_shortlist_and_gate_receive_the_vehicle(self):
        with (
            patch.object(retrieve, "shortlist", wraps=retrieve.shortlist) as shortlist,
            patch.object(gates, "check", wraps=gates.check) as check,
        ):
            self.ask(vehicle="Tarn sedan")
            self.ask()
        self.assertEqual(
            [c.kwargs["vehicle"] for c in shortlist.call_args_list],
            ["Tarn sedan", None],
        )
        self.assertEqual(
            [c.kwargs["vehicle"] for c in check.call_args_list], ["Tarn sedan", None]
        )

    def test_spoken_vehicle_conflict_refuses_before_the_shortlist(self):
        # The chip says Tarn and the question says Larch: context_mismatch, even when the
        # chip-filtered shortlist is empty, and with no Jev call either way.
        with closing(sqlite3.connect(self.pipeline.paths.index)) as conn:
            self.assertEqual(
                retrieve.shortlist(conn, "zeppelin larch", vehicle="Tarn sedan"), []
            )
        for text in ("zeppelin larch", BRACKET + " on the larch pickup"):
            with self.subTest(text=text):
                result = self.ask(text, vehicle="Tarn sedan")
                self.assertEqual(result.verdict, "NONE")
                self.assertEqual(result.debug.reasons, ["context_mismatch"])
                self.assertEqual(self.logged()[-1]["reasons"], ["context_mismatch"])
                self.assertEqual(result.candidates, [])
        self.assertEqual(self.j.calls + self.c.calls, [])
        # Without a chip the same words are an ordinary question, with no context conflict.
        self.assertNotIn("context_mismatch", self.ask("zeppelin larch").debug.reasons)

    def test_pipeline_rejects_unknown_context(self):
        logged = len(self.logged())
        for context in (
            {"vehicle": "Zephyr van"},
            {"vehicle": "tarn sedan"},
            {"vehicle": "all vehicles"},
            {"vehicle": ""},
            {"job": "no-such-document"},
            {"job": "front-brake-pads.md"},
            {"vehicle": "Tarn sedan", "job": "front-brake-pads#6"},
        ):
            with self.subTest(context=context), self.assertRaises(ValueError):
                self.ask(**context)
        self.assertEqual(self.j.calls + self.c.calls, [])
        self.assertEqual(len(self.logged()), logged)

    def test_context_echoed(self):
        context = {"vehicle": "Tarn sedan", "job": "front-brake-pads"}
        passed = self.ask(**context)
        self.assertEqual(passed.verdict, "PASS")
        free = self.ask("weather zeppelin", **context)
        self.assertEqual(free.verdict, "NONE")
        self.j.invalid = True
        failed = self.ask(**context)
        self.assertEqual(failed.verdict, "ERROR")
        for result in (passed, free, failed):
            self.assertEqual(
                (result.vehicle, result.job), ("Tarn sedan", "front-brake-pads")
            )
        self.j.invalid = False
        bare = self.ask()
        self.assertEqual((bare.vehicle, bare.job), (None, None))
        # An all-vehicles document is a job too; the job never narrows retrieval.
        with patch.object(retrieve, "shortlist", wraps=retrieve.shortlist) as shortlist:
            result = self.ask(job="shop-safety")
        self.assertEqual(result.job, "shop-safety")
        self.assertEqual(shortlist.call_args.kwargs, {"k": 12, "vehicle": None})

    def test_source_offsets_map(self):
        result = self.ask(vehicle="Tarn sedan")
        source, citation = result.sources[0], result.citations[0]
        chunk = self.by_id["front-brake-pads#6"]
        self.assertEqual(
            (source.vehicle, source.system, source.section_body),
            ("Tarn sedan", "Brakes", chunk["body"]),
        )
        self.assertGreater(source.citation_offset, 0)
        self.assertEqual(source.text[source.citation_offset :], source.section_body)
        start = citation.start_char_index - source.citation_offset
        end = citation.end_char_index - source.citation_offset
        self.assertEqual(source.section_body[start:end], BRACKET_SENTENCE)
        self.assertEqual(citation.cited_text, BRACKET_SENTENCE)

    def test_every_source_carries_provenance(self):
        # All four fields, for every chunk the pipeline can serve, match the corpus.
        for chunk in self.pipeline.chunks:
            with self.subTest(chunk=chunk["id"]):
                source = self.pipeline._source(chunk)
                self.assertEqual(source.vehicle, chunk["vehicle"])
                self.assertTrue(source.vehicle)
                self.assertEqual(source.system, chunk["system"])
                self.assertTrue(source.system)
                self.assertEqual(source.section_body, chunk["body"])
                self.assertGreater(source.citation_offset, 0)
                self.assertEqual(
                    source.text[source.citation_offset :], source.section_body
                )

    def test_quoted_citations_start_at_the_offset(self):
        self.j.title, self.j.pick, self.j.kind = (
            FRONT_TARN,
            "Working under the car",
            "hazard",
        )
        result = self.ask(
            "can i work under the car on just the jack", vehicle="Tarn sedan"
        )
        self.assertEqual(result.verdict, "QUOTED")
        self.assertEqual([s.chunk_id for s in result.sources], ["front-brake-pads#9"])
        source, citation = result.sources[0], result.citations[0]
        self.assertEqual(citation.start_char_index, source.citation_offset)
        self.assertEqual(citation.cited_text, source.section_body)

    def test_debug_cost_unknown_vs_zero(self):
        result = self.ask(vehicle="Tarn sedan")
        self.assertEqual(
            [(c.stage, c.cost_usd) for c in result.debug.costs],
            [(u.stage, u.cost_usd) for u in result.usage],
        )
        self.assertEqual(
            [c.stage for c in result.debug.costs], ["pick", "generate", "verify"]
        )
        self.assertAlmostEqual(result.debug.total_cost_usd, 0.004)
        # A stage whose cost the provider did not report makes the total unknown, not zero.
        self.j.cost = None
        unknown = self.ask(vehicle="Tarn sedan")
        self.assertEqual(unknown.verdict, "PASS")
        self.assertIn(None, [c.cost_usd for c in unknown.debug.costs])
        self.assertIsNone(unknown.debug.total_cost_usd)
        # A failed stage was attempted and its cost is unknown too.
        with patch.object(self.j, "call", side_effect=jev.Fatal("sanitized")):
            failed = self.ask(vehicle="Tarn sedan")
        self.assertEqual(failed.verdict, "ERROR")
        self.assertEqual(
            [(c.stage, c.cost_usd) for c in failed.debug.costs], [("pick", None)]
        )
        self.assertIsNone(failed.debug.total_cost_usd)
        # Reported zero is a known zero.
        self.j.cost, self.c.cost = 0.0, 0.0
        zero = self.ask(vehicle="Tarn sedan")
        self.assertEqual(zero.debug.total_cost_usd, 0.0)
        self.assertIsNotNone(zero.debug.total_cost_usd)
        # No stage attempted costs nothing.
        free = self.ask("weather zeppelin")
        self.assertEqual((free.debug.costs, free.debug.total_cost_usd), ([], 0.0))

    def test_debug_probabilities_timings_and_hashes(self):
        result = self.ask(vehicle="Tarn sedan")
        debug = result.debug
        self.assertIsInstance(debug, DebugInfo)
        self.assertEqual(
            set(debug.probabilities),
            {
                "pick.type",
                "pick.passage",
                "pick.answerable",
                "pick.severity",
                "verify.supported_0",
                "verify.responsive",
            },
        )
        passage = debug.probabilities["pick.passage"]
        self.assertEqual(passage["front-brake-pads#6"], 1.0)
        self.assertIn("none", passage)
        self.assertFalse(any(k.startswith("p_") for k in passage))
        self.assertEqual(debug.probabilities["pick.answerable"], {"noul": 0.99})
        self.assertEqual(debug.probabilities["pick.severity"]["medium"], 1.0)
        self.assertEqual(debug.shortlist_size, len(passage) - 1)
        self.assertEqual(debug.shortlist_size, 12)
        self.assertEqual(debug.pick, "front-brake-pads#6")
        self.assertEqual(debug.timings_ms, result.timings_ms)
        self.assertIn("total", debug.timings_ms)
        self.assertEqual(
            (debug.prompt_hash, debug.config_hash, debug.corpus_hash),
            (
                self.pipeline.prompt_hash,
                self.settings.config_hash,
                self.pipeline.corpus_hash,
            ),
        )
        # A rerun keeps both drafts' verifier probabilities apart.
        self.c.bad = 1
        self.c.calls = []
        rerun = self.ask(vehicle="Tarn sedan")
        self.assertEqual(rerun.verdict, "RERUN_PASS")
        self.assertIn("verify_2.responsive", rerun.debug.probabilities)
        # A free NONE has no pick and no probabilities.
        free = self.ask("weather zeppelin")
        self.assertEqual(
            (free.debug.probabilities, free.debug.shortlist_size, free.debug.pick),
            ({}, 0, None),
        )

    def test_cancel_clears_candidates_and_forces_high(self):
        real = gates.check

        def cancelled_after_gate(*args, **kwargs):
            result = real(*args, **kwargs)
            self.event.set()
            return result

        self.j.severity = "low"
        with patch.object(gates, "check", side_effect=cancelled_after_gate):
            result = self.ask()
        self.assertTrue(result.cancelled)
        self.assertEqual(result.verdict, "ERROR")
        self.assertEqual(result.candidates, [])
        self.assertIsNone(result.board)
        self.assertEqual(result.severity, "high")
        self.assertEqual(result.debug.reasons, ["ambiguous_job", "cancelled"])

    def test_unexpected_failure_clears_candidates(self):
        def broken(*args, **kwargs):
            raise RuntimeError("boom")

        with patch.object(self.pipeline, "_source", side_effect=broken):
            result = self.ask(vehicle="Tarn sedan")
        self.assertEqual(result.verdict, "ERROR")
        self.assertEqual((result.candidates, result.sources), ([], []))
        self.assertEqual(result.severity, "high")
        self.assertEqual(result.debug.reasons, ["internal_error"])

    def test_step_duration_answer_never_binds_the_job_duration(self):
        # A digit-valued corpus, so the verifier, not the spelled-number check, is what refuses.
        corpus = Path(self.temp.name) / "duration-corpus"
        corpus.mkdir(exist_ok=True)
        (corpus / "oil.md").write_text(
            "---\ntitle: Engine oil change\nvehicle: Tarn sedan\n---\n"
            "SYNTHETIC TEST DOCUMENT. All values are invented.\n"
            "## [task] Overview\nAn engine oil change on the Tarn sedan takes about 30 minutes.\n"
            "## [step] 1. Drain\nLet the oil drain for 10 minutes.\n"
        )
        pipeline = Pipeline(
            self.settings,
            Path(self.temp.name) / "duration-data",
            corpus_dir=corpus,
            clients=lambda: (self.j, self.c),
        )
        text = "how long should the oil drain during the oil change"
        self.j.title = "Tarn sedan | Engine oil change"
        ask = lambda: pipeline.ask(  # noqa: E731
            text, request_id=str(uuid4()), cancel=self.event, vehicle="Tarn sedan"
        )
        # The gate refuses the overview for a step question.
        self.j.pick = "Overview"
        self.assertEqual(ask().debug.reasons, ["context_mismatch"])
        self.assertEqual(self.c.calls, [])
        # The drain step answers it.
        self.j.pick = "1. Drain"
        self.c.cite = "Let the oil drain for 10 minutes."
        self.assertEqual(ask().verdict, "PASS")
        # Were the gate to let the overview through, the verifier still refuses its minutes.
        self.j.pick = "Overview"
        self.c.cite = "An engine oil change on the Tarn sedan takes about 30 minutes."
        self.c.answer = "Let the oil drain for 30 minutes."
        self.c.calls = []
        with (
            patch.object(gates, "check", return_value=gates.GateResult(True, "ok", [])),
            patch.object(checks, "number_bound", wraps=checks.number_bound) as bound,
        ):
            result = ask()
        self.assertNotIn(result.verdict, ("PASS", "RERUN_PASS"))
        self.assertIn("number_not_bound", result.debug.reasons)
        self.assertIn("drain", bound.call_args.kwargs["asked"].anchors)
        # A part said apart from the job phrase is not the job's duration either.
        loose = "how long does the oil take in an oil change"
        self.c.answer = "The oil takes about 30 minutes."
        with patch.object(
            gates, "check", return_value=gates.GateResult(True, "ok", [])
        ):
            result = pipeline.ask(
                loose, request_id=str(uuid4()), cancel=self.event, vehicle="Tarn sedan"
            )
        self.assertNotIn(result.verdict, ("PASS", "RERUN_PASS"))
        self.assertIn("number_not_bound", result.debug.reasons)


class SystemsIndexTests(unittest.TestCase):
    """The sidecar map reaches the index, the identity check and every projection."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.corpus = self.root / "corpus"
        self.corpus.mkdir()
        (self.corpus / "rear.md").write_text(DOC)
        (self.corpus / "front.md").write_text(DOC.replace("Rear", "Front"))
        self.j, self.c = FakeJev(), FakeClaude()
        self.settings = load_settings(environ={})

    def map_path(self, **systems):
        docs = {"rear": "Brakes", "front": "Brakes", **systems}
        path = self.root / "systems.json"
        path.write_text(
            json.dumps(
                {
                    "version": "systems-v1",
                    "systems": [
                        "Brakes",
                        "Fluids & filters",
                        "Electrical",
                        "Shop safety",
                    ],
                    "documents": docs,
                }
            )
        )
        return path

    def open(self, path):
        return Pipeline(
            self.settings,
            self.root / "data",
            corpus_dir=self.corpus,
            systems_path=path,
            clients=lambda: (self.j, self.c),
        )

    def test_pipeline_cold_index_has_systems(self):
        pipeline = self.open(self.map_path(front="Electrical"))
        self.assertEqual(
            {c["doc"]: c["system"] for c in pipeline.chunks},
            {"rear": "Brakes", "front": "Electrical"},
        )
        self.assertTrue(all(c["synthetic"] in (0, 1) for c in pipeline.chunks))

    def test_bundled_pipeline_loads_the_bundled_map(self):
        pipeline = Pipeline(
            self.settings,
            self.root / "bundled",
            clients=lambda: (self.j, self.c),
        )
        self.assertEqual(len({c["doc"] for c in pipeline.chunks}), 16)
        self.assertTrue(all(c["system"] for c in pipeline.chunks))

    def test_reuse_with_unchanged_map(self):
        path = self.map_path()
        self.open(path)
        with patch.object(db, "ingest", wraps=db.ingest) as ingest:
            self.open(path)
            self.assertEqual(ingest.call_count, 0)

    def test_rebuild_on_map_only_change(self):
        self.open(self.map_path())
        with patch.object(db, "ingest", wraps=db.ingest) as ingest:
            pipeline = self.open(self.map_path(front="Shop safety"))
            self.assertEqual(ingest.call_count, 1)
        self.assertEqual(
            {c["doc"]: c["system"] for c in pipeline.chunks}["front"], "Shop safety"
        )
        # and dropping the map is a different identity again
        with patch.object(db, "ingest", wraps=db.ingest) as ingest:
            self.open(None)
            self.assertEqual(ingest.call_count, 1)

    def test_empty_map_file_fails_validation(self):
        path = self.root / "empty.json"
        path.write_bytes(b"")
        with self.assertRaises(ValueError):
            self.open(path)

    def test_banner_flag_follows_the_outside_of_chunk_marker(self):
        (self.corpus / "front.md").write_text(
            DOC.replace(
                "SYNTHETIC TEST DOCUMENT. All values are invented.\n", ""
            ).replace("Lift the rear safely.", "SYNTHETIC TEST DOCUMENT in a body.")
        )
        pipeline = self.open(self.map_path())
        self.assertEqual(pipeline.synthetic, {"rear": True, "front": False})

    def test_shortlist_and_docs_agree_on_system_and_synthetic(self):
        (self.corpus / "front.md").write_text(
            DOC.replace(
                "SYNTHETIC TEST DOCUMENT. All values are invented.\n", ""
            ).replace("Rear", "Front")
        )
        pipeline = self.open(self.map_path(front="Electrical"))
        with closing(sqlite3.connect(pipeline.paths.index)) as conn:
            rows = retrieve.shortlist(conn, "bracket bolt torque")
            docs = {d["doc"]: d for d in db.list_documents(conn)}
        self.assertTrue(rows)
        self.assertEqual(
            {r["doc"]: r["synthetic"] for r in rows}, {"rear": True, "front": False}
        )
        self.assertEqual(
            {r["doc"]: r["system"] for r in rows},
            {"rear": "Brakes", "front": "Electrical"},
        )
        for row in rows:
            self.assertEqual(row["system"], docs[row["doc"]]["system"])
            self.assertEqual(row["synthetic"], docs[row["doc"]]["synthetic"])
            self.assertIsInstance(row["synthetic"], bool)


class BoardPointerTests(unittest.TestCase):
    """The NONE path's metadata-only board pointer, on the bundled corpus."""

    ASK = "weather zeppelin"
    SENT_Q, SENT_A, SENT_N = "SENTQ9141", "SENTA9142", "SENTN9143"

    def setUp(self):
        from app.board import SqliteBoardStore
        from app.roster import Employee

        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.store = SqliteBoardStore(root / "board.sqlite3")
        self.j, self.c = FakeJev(), FakeClaude()
        self.j.title, self.j.pick = FRONT_TARN, "5. Fit new pads and torque"
        self.c.cite = BRACKET_SENTENCE
        self.event = threading.Event()
        self.pipeline = Pipeline(
            load_settings(environ={}),
            root / "data",
            clients=lambda: (self.j, self.c),
            board=self.store,
        )
        self.jordan = Employee("4417", "Jordan R.", "technician", "Bay 3")
        self.dana = Employee("5120", "Dana M.", "lead", "Bay 1")
        self.n = 0

    def post(self, question, vehicle="Tarn sedan", job=None, system=None):
        self.n += 1
        return self.store.create_post(
            self.jordan, question, "low", True, vehicle, job, system, f"k{self.n}"
        )

    def ask(self, text=ASK, **context):
        return self.pipeline.ask(
            text, request_id=str(uuid4()), cancel=self.event, **context
        )

    def logged(self):
        with closing(sqlite3.connect(self.pipeline.paths.logs)) as conn:
            return [
                json.loads(r[0]) for r in conn.execute("select metadata from requests")
            ]

    def test_identical_pointer(self):
        p = self.post(self.ASK)
        result = self.ask(vehicle="Tarn sedan")
        self.assertEqual(result.verdict, "NONE")
        self.assertEqual(
            (result.board.post_id, result.board.identical, result.board.status),
            (p["id"], True, "open"),
        )
        row = self.logged()[0]
        self.assertEqual(
            (row["board_post_id"], row["board_identical"]), (p["id"], True)
        )

    def test_related_pointer(self):
        p = self.post("is the weather zeppelin forecast ready")
        result = self.ask(vehicle="Tarn sedan")
        self.assertEqual(
            (result.board.post_id, result.board.identical), (p["id"], False)
        )
        self.assertEqual(self.logged()[0]["board_identical"], False)

    def test_no_pointer_without_a_match(self):
        self.post("oil filter wrench size")
        result = self.ask(vehicle="Tarn sedan")
        self.assertIsNone(result.board)
        row = self.logged()[0]
        self.assertEqual((row["board_post_id"], row["board_identical"]), (None, None))

    def test_same_vehicle_different_job_is_related_only(self):
        p = self.post(self.ASK, job="front-brake-pads", system="Brakes")
        result = self.ask(vehicle="Tarn sedan", job="front-brake-pads-larch")
        self.assertEqual(
            (result.board.post_id, result.board.identical), (p["id"], False)
        )

    def test_job_derives_system_for_identical(self):
        # A post made from a job carries that job's system; an Ask from the same job matches it.
        p = self.post(self.ASK, job="front-brake-pads", system="Brakes")
        same = self.ask(vehicle="Tarn sedan", job="front-brake-pads")
        self.assertEqual((same.board.post_id, same.board.identical), (p["id"], True))
        without = self.ask(vehicle="Tarn sedan")
        self.assertEqual(
            (without.board.post_id, without.board.identical), (p["id"], False)
        )

    def test_no_pointer_when_candidates(self):
        self.post(BRACKET)
        result = self.ask(BRACKET)
        self.assertTrue(result.candidates)
        self.assertIsNone(result.board)
        self.assertIsNone(self.logged()[0]["board_post_id"])

    def test_no_pointer_on_context_conflict(self):
        self.post("rear brake pads on the Larch pickup")
        result = self.ask("rear brake pads on the Larch pickup", vehicle="Tarn sedan")
        self.assertEqual(result.debug.reasons, ["context_mismatch"])
        self.assertIsNone(result.board)

    def test_no_pointer_on_error_or_late_cancel(self):
        self.post(BRACKET)
        self.j.invalid = True
        errored = self.ask(BRACKET, vehicle="Tarn sedan")
        self.assertEqual(errored.verdict, "ERROR")
        self.assertIsNone(errored.board)
        self.j.invalid = False
        self.post(self.ASK)

        def cancelled_shortlist(*args, **kwargs):
            self.event.set()
            return []

        with patch.object(retrieve, "shortlist", side_effect=cancelled_shortlist):
            late = self.ask(vehicle="Tarn sedan")
        self.assertTrue(late.cancelled)
        self.assertIsNone(late.board)
        self.assertIsNone(self.logged()[-1]["board_post_id"])

    def test_later_corpus_hit_has_no_pointer(self):
        self.post(BRACKET)
        result = self.ask(BRACKET, vehicle="Tarn sedan", job="front-brake-pads")
        self.assertEqual(result.verdict, "PASS")
        self.assertIsNone(result.board)

    def test_no_board_text_anywhere(self):
        first = self.post(f"weather zeppelin forecast {self.SENT_Q}")
        a1 = self.store.add_answer(first["id"], self.jordan, self.SENT_A)
        self.store.approve(a1["id"], self.dana)
        second = self.post("weather zeppelin radar")
        a2 = self.store.add_answer(second["id"], self.jordan, self.SENT_N)
        self.store.approve(a2["id"], self.dana)
        self.store.add_note(
            a2["id"],
            self.dana,
            "front-brake-pads",
            {"vehicle": "Tarn sedan", "system": "Brakes", "job": "front-brake-pads"},
            {
                "front-brake-pads": {
                    "synthetic": True,
                    "vehicle": "Tarn sedan",
                    "system": "Brakes",
                }
            },
        )
        responses = [
            self.ask(text, vehicle="Tarn sedan")
            for text in (
                self.ASK,
                "weather zeppelin radar",
                f"weather zeppelin forecast {self.SENT_Q}",
            )
        ]
        self.assertTrue(all(r.board is not None for r in responses))
        self.assertTrue(any(r.board.identical for r in responses))
        blob = json.dumps(
            [r.model_dump(mode="json") for r in responses]
            + self.logged()
            + self.j.calls
            + self.c.calls,
            default=str,
        )
        for sentinel in (self.SENT_A, self.SENT_N):
            self.assertNotIn(sentinel, blob)
        # The asker's own words are theirs; the post's unmatched sentinel must not appear when the
        # asker never typed it.
        quiet = json.dumps(
            [
                self.ask(text, vehicle="Tarn sedan").model_dump(mode="json")
                for text in (self.ASK,)
            ]
            + self.logged()
            + self.j.calls
            + self.c.calls,
            default=str,
        )
        self.assertNotIn(self.SENT_Q, quiet)

    def test_a_tip_is_never_a_pointer(self):
        # A tip on the exact scope, with text equal to the Ask: a question there would be identical.
        scope = {"vehicle": "Tarn sedan", "job": "rear-brake-pads"}
        self.store.create_tip(self.jordan, self.ASK, *scope.values(), "Brakes", "t1")
        self.store.create_tip(
            self.jordan, "weather zeppelin forecast", "Tarn sedan", None, None, "t2"
        )
        for text, context in ((self.ASK, scope), ("weather zeppelin radar", scope),
                              (self.ASK, {"vehicle": "Tarn sedan"})):
            with self.subTest(text=text, context=context):
                result = self.ask(text, **context)
                self.assertEqual(result.verdict, "NONE")
                self.assertIsNone(result.board)
                self.assertNotIn("board_unavailable", result.debug.reasons)
        question = self.post(self.ASK, job="rear-brake-pads", system="Brakes")
        result = self.ask(**scope)
        self.assertEqual(
            (result.board.post_id, result.board.identical), (question["id"], True)
        )

    def test_no_board_read_except_on_plain_none(self):
        from unittest.mock import MagicMock

        spy = MagicMock()
        spy.identical.return_value = spy.related.return_value = None
        self.pipeline.board = spy
        # PASS, candidates, context conflict, ERROR and cancelled: no read at all.
        self.assertEqual(
            self.ask(BRACKET, vehicle="Tarn sedan", job="front-brake-pads").verdict,
            "PASS",
        )
        self.assertTrue(self.ask(BRACKET).candidates)
        self.ask("rear brake pads on the Larch pickup", vehicle="Tarn sedan")
        self.j.invalid = True
        self.assertEqual(self.ask(BRACKET, vehicle="Tarn sedan").verdict, "ERROR")
        self.j.invalid = False
        self.event.set()
        self.assertTrue(self.ask(self.ASK, vehicle="Tarn sedan").cancelled)
        spy.identical.assert_not_called()
        spy.related.assert_not_called()
        self.event.clear()
        self.ask(self.ASK, vehicle="Tarn sedan")
        spy.identical.assert_called_once()

    def test_cancel_during_lookup_is_cancelled_with_no_pointer(self):
        self.post(self.ASK)
        real = self.store.identical

        def cancelling(*args):
            self.event.set()
            return real(*args)

        with patch.object(self.store, "identical", side_effect=cancelling):
            late = self.ask(vehicle="Tarn sedan")
        self.assertTrue(late.cancelled)
        self.assertEqual(late.verdict, "ERROR")
        self.assertIsNone(late.board)
        self.assertIsNone(self.logged()[-1]["board_post_id"])

    def test_a_broken_board_degrades_to_no_pointer(self):
        for broken in (KeyError("id"), TypeError("x"), ValueError("y")):
            with patch.object(self.store, "identical", side_effect=broken):
                result = self.ask(vehicle="Tarn sedan")
            self.assertEqual(result.verdict, "NONE")
            self.assertIsNone(result.board)
            self.assertIn("board_unavailable", result.debug.reasons)
        self.assertEqual(len(self.logged()), 3)

    def test_a_working_board_adds_no_unavailable_reason(self):
        self.assertNotIn("board_unavailable", self.ask().debug.reasons)
