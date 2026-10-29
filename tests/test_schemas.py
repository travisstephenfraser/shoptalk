import json
import unittest
from uuid import uuid4

from pydantic import ValidationError

from app.schemas import AskRequest, AskResponse, Bootstrap, ReadyEvent, UsageEntry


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
            protocol_version=1, token=token, overrides={"TYPESAFE_API_KEY": "secret"}
        )
        self.assertNotIn(token, repr(bootstrap))
        self.assertNotIn("secret", repr(bootstrap))
        for change in (
            {"token": "short"},
            {"protocol_version": 2},
            {"protocol_version": True},
            {"arbitrary": "x"},
            {"overrides": {"URL": "https://evil"}},
        ):
            with self.assertRaises(ValidationError):
                Bootstrap.model_validate(
                    {"protocol_version": 1, "token": token, **change}
                )

    def test_ready_event_requires_exact_protocol_and_real_port(self):
        self.assertEqual(ReadyEvent(port=12345).protocol_version, 1)
        for change in (
            {"port": 0},
            {"port": 65536},
            {"port": True},
            {"protocol_version": 2},
            {"protocol_version": True},
            {"event": "other"},
        ):
            with self.assertRaises(ValidationError):
                ReadyEvent.model_validate({"port": 12345, **change})
