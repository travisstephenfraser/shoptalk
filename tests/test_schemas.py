import json
import unittest
from uuid import uuid4

from pydantic import ValidationError

from app.schemas import (
    AskRequest,
    AskResponse,
    Bootstrap,
    BoardPointer,
    DebugInfo,
    ReadyEvent,
    Source,
    StageCost,
    UsageEntry,
)


class WireSchemasTests(unittest.TestCase):
    def test_text_is_trimmed_nonblank_and_bounded_no_unknown_fields(self):
        request_id = str(uuid4())
        self.assertEqual(AskRequest(request_id=request_id, text=" hi ").text, "hi")
        for text in ("", " \n\t", "a" * 4001):
            with self.assertRaises(ValidationError):
                AskRequest(request_id=request_id, text=text)
        with self.assertRaises(ValidationError):
            AskRequest(request_id="not-a-uuid", text="hello")
        with self.assertRaises(ValidationError):
            AskRequest.model_validate(
                {"request_id": request_id, "text": "hello", "url": "http://evil"}
            )

    def test_unknown_cost_is_null_not_zero_and_rejects_nonfinite(self):
        entry = UsageEntry(
            stage="pick", provider="typesafe", requested_model="jev-1.13.0"
        )
        self.assertIsNone(json.loads(entry.model_dump_json())["cost_usd"])
        for value in (-1, float("nan"), float("inf")):
            with self.assertRaises(ValidationError):
                UsageEntry(
                    stage="pick",
                    provider="typesafe",
                    requested_model="jev-1.13.0",
                    cost_usd=value,
                )

    def test_complete_error_response_roundtrips_uuid(self):
        response = AskResponse(
            request_id=uuid4(),
            heard="hello",
            type=None,
            verdict="ERROR",
            answer="",
            warnings=[],
            sources=[],
            citations=[],
            timings_ms={},
            usage=[],
            error={"code": "not_available", "message": "Not implemented."},
        )
        self.assertEqual(
            AskResponse.model_validate_json(response.model_dump_json()), response
        )
        self.assertFalse(response.cancelled)

    def test_bootstrap_token_and_overrides_are_private_and_strict(self):
        token = "b" * 64
        bootstrap = Bootstrap(
            protocol_version=2, token=token, overrides={"TYPESAFE_API_KEY": "secret"}
        )
        self.assertNotIn(token, repr(bootstrap))
        self.assertNotIn("secret", repr(bootstrap))
        for change in (
            {"token": "short"},
            {"protocol_version": 1},
            {"protocol_version": True},
            {"arbitrary": "x"},
            {"overrides": {"URL": "https://evil"}},
        ):
            with self.assertRaises(ValidationError):
                Bootstrap.model_validate(
                    {"protocol_version": 2, "token": token, **change}
                )

    def test_ready_event_v2(self):
        self.assertEqual(ReadyEvent(port=12345).protocol_version, 2)

    def test_bootstrap_v2_valid_token_accepted(self):
        bootstrap = Bootstrap.model_validate({"protocol_version": 2, "token": "a" * 64})
        self.assertEqual(bootstrap.protocol_version, 2)

    def test_bootstrap_rejects_old_and_malformed_versions(self):
        for version in (1, 2.0, True, "2"):
            with self.assertRaises(ValidationError, msg=repr(version)):
                Bootstrap.model_validate(
                    {"protocol_version": version, "token": "a" * 64}
                )

    def test_ask_fields_and_defaults(self):
        rid = str(uuid4())
        request = AskRequest(request_id=rid, text="hi")
        self.assertIsNone(request.vehicle)
        self.assertIsNone(request.job)
        request = AskRequest(request_id=rid, text="hi", vehicle="v", job="j")
        self.assertEqual((request.vehicle, request.job), ("v", "j"))
        source = Source(
            chunk_id="a#1", document="a", section="s", type="step", text="t",
            synthetic=True,
        )
        self.assertEqual(
            (source.vehicle, source.system, source.section_body, source.citation_offset),
            ("", "", "", 0),
        )
        response = AskResponse(
            request_id=rid, heard="h", type=None, verdict="NONE", answer="",
            warnings=[], sources=[], citations=[], timings_ms={}, usage=[],
        )
        self.assertIsNone(response.severity)
        self.assertIsNone(response.vehicle)
        self.assertIsNone(response.job)
        self.assertEqual(response.candidates, [])
        self.assertIsNone(response.board)
        self.assertIsNone(response.debug)
        with self.assertRaises(ValidationError):
            AskResponse.model_validate(
                {**response.model_dump(), "severity": "critical"}
            )

    def test_board_pointer_is_metadata_only(self):
        self.assertEqual(
            list(BoardPointer.model_fields),
            ["post_id", "severity", "status", "identical"],
        )
        ok = {"post_id": 3, "severity": "high", "status": "open", "identical": False}
        BoardPointer.model_validate(ok)
        for extra in ("question", "answer", "note"):
            with self.assertRaises(ValidationError):
                BoardPointer.model_validate({**ok, extra: "text"})

    def test_debug_total_cost_unknown_when_any_stage_unknown(self):
        base = dict(
            probabilities={"q": {"a": 0.5}}, shortlist_size=3, pick=None,
            reasons=[], timings_ms={}, prompt_hash="p", config_hash="c",
            corpus_hash="k",
        )
        known = DebugInfo.from_costs(
            costs=[StageCost(stage="a", cost_usd=0.01), StageCost(stage="b", cost_usd=0.0)],
            **base,
        )
        self.assertAlmostEqual(known.total_cost_usd, 0.01)
        unknown = DebugInfo.from_costs(
            costs=[StageCost(stage="a", cost_usd=0.01), StageCost(stage="b", cost_usd=None)],
            **base,
        )
        self.assertIsNone(unknown.total_cost_usd)
        with self.assertRaises(ValidationError):
            DebugInfo(
                costs=[StageCost(stage="b", cost_usd=None)], total_cost_usd=0.0, **base
            )
        two = [StageCost(stage="a", cost_usd=0.01), StageCost(stage="b", cost_usd=0.0)]
        DebugInfo(costs=two, total_cost_usd=0.01, **base)
        for bad in (None, 0.005, 0.02):
            with self.assertRaises(ValidationError, msg=repr(bad)):
                DebugInfo(costs=two, total_cost_usd=bad, **base)
        with self.assertRaises(ValidationError):
            StageCost(stage="a", cost_usd=-0.5)
        with self.assertRaises(ValidationError):
            DebugInfo.from_costs(costs=[], **{**base, "timings_ms": {"x": -1.0}})
        with self.assertRaises(ValidationError):
            DebugInfo.from_costs(costs=[], **{**base, "probabilities": {"q": {"a": -0.1}}})

    def test_ready_event_requires_exact_protocol_and_real_port(self):
        for change in (
            {"port": 0},
            {"port": 65536},
            {"port": True},
            {"protocol_version": 1},
            {"protocol_version": True},
            {"event": "other"},
        ):
            with self.assertRaises(ValidationError):
                ReadyEvent.model_validate({"port": 12345, **change})
