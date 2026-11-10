import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.config import Settings, load_settings
from app.schemas import AskResponse, HealthResponse, TranscriptionResponse
from app.server import create_app
from app.services import ServiceError

TOKEN = "a" * 64
AUTH = {"Authorization": f"Bearer {TOKEN}"}


class FoundationServices:
    def __init__(self, settings: Settings, model_path: Path | None = None):
        self.settings = settings
        self.model_path = model_path

    def status(self) -> HealthResponse:
        settings = self.settings
        jev_key = (
            settings.openrouter_api_key
            if settings.jev_provider == "openrouter"
            else settings.typesafe_api_key
        )
        claude_key = (
            settings.openrouter_api_key
            if settings.claude_provider == "openrouter"
            else settings.anthropic_api_key
        )
        return HealthResponse.model_validate(
            {
                "index_ready": False,
                "providers": {
                    "jev": {
                        "provider": settings.jev_provider,
                        "configured": bool(jev_key),
                        "supported": settings.defaults["profiles"]["jev"][
                            settings.jev_provider
                        ]["supported"],
                    },
                    "claude": {
                        "provider": settings.claude_provider,
                        "configured": bool(claude_key),
                        "supported": settings.defaults["profiles"]["claude"][
                            settings.claude_provider
                        ]["supported"],
                    },
                },
                "voice": {
                    "available": False,
                    "model_present": self.model_path is not None
                    and self.model_path.is_file(),
                    "reason": "not_implemented",
                },
                "operations": {"ask": False, "transcribe": False},
            }
        )

    def ask(
        self,
        text: str,
        *,
        request_id: str,
        cancel: threading.Event,
        vehicle: str | None = None,
        job: str | None = None,
    ) -> AskResponse:
        raise ServiceError(
            "not_available", 503, "Test foundation operation unavailable."
        )

    def transcribe(
        self, wav: bytes, *, request_id: str, cancel: threading.Event
    ) -> TranscriptionResponse:
        raise ServiceError(
            "not_available", 503, "Test foundation operation unavailable."
        )

    def cancel(self, request_id: str) -> bool:
        return False


class FakeServices:
    def __init__(self, settings):
        self.foundation = FoundationServices(settings)
        self.seen = []

    def status(self) -> HealthResponse:
        return self.foundation.status()

    def ask(
        self,
        text: str,
        *,
        request_id: str,
        cancel: threading.Event,
        vehicle: str | None = None,
        job: str | None = None,
    ) -> AskResponse:
        self.seen.append(("ask", text, request_id, cancel))
        self.context = {"vehicle": vehicle, "job": job}
        return AskResponse(
            request_id=request_id,
            heard=text,
            type=None,
            verdict="NONE",
            answer="",
            warnings=[],
            sources=[],
            citations=[],
            timings_ms={},
            usage=[],
        )

    def transcribe(
        self, wav: bytes, *, request_id: str, cancel: threading.Event
    ) -> TranscriptionResponse:
        self.seen.append(("transcribe", wav, request_id, cancel))
        return TranscriptionResponse(
            request_id=request_id, heard="TEST FAKE", timings_ms={}
        )

    def cancel(self, request_id: str) -> bool:
        self.seen.append(("cancel", request_id))
        return False


class ServerFoundationTests(unittest.TestCase):
    def setUp(self):
        self.settings = load_settings(environ={}).model_copy(
            update={"session_token": SecretStr(TOKEN)}
        )
        self.services = FakeServices(self.settings)
        self.client = TestClient(create_app(self.settings, self.services))
        self.addCleanup(self.client.close)

    def test_every_route_requires_token_including_health_and_unknown_paths(self):
        for path in ("/healthz", "/ask", "/transcribe", "/cancel", "/docs", "/unknown"):
            for headers in ({}, {"Authorization": "Bearer wrong"}):
                response = self.client.get(path, headers=headers)
                self.assertEqual(response.status_code, 401)
                self.assertEqual(response.json()["error"]["code"], "unauthorized")
        self.assertEqual(self.services.seen, [])

    def test_health_exposes_flags_no_secrets_and_no_false_readiness(self):
        response = self.client.get("/healthz", headers=AUTH)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["protocol_version"], 2)
        self.assertFalse(body["index_ready"])
        self.assertFalse(body["voice"]["available"])
        self.assertFalse(body["operations"]["ask"])
        self.assertNotIn(TOKEN, response.text)

    def test_native_telemetry_is_explicitly_disabled_even_with_inherited_export_settings(
        self,
    ):
        with patch.dict(
            "os.environ",
            {
                "FASTAPI_OTEL_AUTO_CONFIGURE": "true",
                "OTEL_EXPORTER_OTLP_ENDPOINT": "http://127.0.0.1:1",
            },
        ):
            app = create_app(self.settings, self.services)
        self.assertFalse(app._native_telemetry.enabled())
        self.assertFalse(app._telemetry["auto_configure"])

    def test_docs_debug_and_cors_are_disabled(self):
        for path in ("/docs", "/redoc", "/openapi.json"):
            self.assertEqual(self.client.get(path, headers=AUTH).status_code, 404)
        response = self.client.options(
            "/ask",
            headers={
                **AUTH,
                "Origin": "https://evil",
                "Access-Control-Request-Method": "POST",
            },
        )
        self.assertNotIn("access-control-allow-origin", response.headers)

    def test_json_validation_errors_never_echo_input(self):
        for data in (
            {"request_id": "fake-secret", "text": "secret"},
            {"request_id": str(uuid4()), "text": " "},
            {"request_id": str(uuid4()), "text": "a" * 4001},
        ):
            response = self.client.post("/ask", headers=AUTH, json=data)
            self.assertEqual(response.status_code, 422)
            self.assertEqual(response.json()["error"]["code"], "invalid_input")
            self.assertNotIn("fake-secret", response.text)
        self.assertEqual(self.services.seen, [])

    def test_service_boundary_preserves_id_and_text(self):
        request_id = str(uuid4())
        response = self.client.post(
            "/ask", headers=AUTH, json={"request_id": request_id, "text": " hi "}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["request_id"], request_id)
        self.assertEqual(self.services.seen[0][:3], ("ask", "hi", request_id))

    def test_route_forwards_vehicle(self):
        request_id = str(uuid4())
        response = self.client.post(
            "/ask",
            headers=AUTH,
            json={
                "request_id": request_id,
                "text": "how tight do the front caliper bracket bolts go",
                "vehicle": "Tarn sedan",
                "job": "front-brake-pads",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self.services.context, {"vehicle": "Tarn sedan", "job": "front-brake-pads"}
        )
        response = self.client.post(
            "/ask", headers=AUTH, json={"request_id": str(uuid4()), "text": "hi"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.services.context, {"vehicle": None, "job": None})

    def test_foundation_operations_honestly_unavailable(self):
        client = TestClient(
            create_app(self.settings, FoundationServices(self.settings))
        )
        with client:
            response = client.post(
                "/ask", headers=AUTH, json={"request_id": str(uuid4()), "text": "hello"}
            )
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json()["error"]["code"], "not_available")
            response = client.post(
                "/transcribe",
                headers=AUTH,
                data={"request_id": str(uuid4())},
                files={"file": ("test.wav", b"RIFF-not-real", "audio/wav")},
            )
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json()["error"]["code"], "not_available")
            request_id = str(uuid4())
            for _ in range(2):
                self.assertEqual(
                    client.post(
                        "/cancel", headers=AUTH, json={"request_id": request_id}
                    ).json(),
                    {"request_id": request_id, "cancelled": False},
                )

    def test_multipart_never_spools_audio_to_disk_and_preserves_service_boundary(self):
        import tempfile

        opened = []

        def memory_file(*args, **kwargs):
            stream = tempfile.SpooledTemporaryFile(*args, **kwargs)  # noqa: SIM115 - route owns and closes it
            opened.append(stream)
            return stream

        request_id = str(uuid4())
        with patch(
            "starlette.formparsers.SpooledTemporaryFile", side_effect=memory_file
        ):
            response = self.client.post(
                "/transcribe",
                headers=AUTH,
                data={"request_id": request_id},
                files={"file": ("audio.wav", b"x" * 1500000, "audio/wav")},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self.services.seen[0][:3], ("transcribe", b"x" * 1500000, request_id)
        )
        self.assertTrue(opened)
        self.assertTrue(all(not stream._rolled and stream.closed for stream in opened))

    def test_truncated_multipart_closes_incomplete_memory_files(self):
        import tempfile

        opened = []

        def memory_file(*args, **kwargs):
            stream = tempfile.SpooledTemporaryFile(*args, **kwargs)  # noqa: SIM115 - route owns and closes it
            opened.append(stream)
            return stream

        with patch(
            "starlette.formparsers.SpooledTemporaryFile", side_effect=memory_file
        ):
            response = self.client.post(
                "/transcribe",
                headers={**AUTH, "Content-Type": "multipart/form-data; boundary=x"},
                content=b'--x\r\nContent-Disposition: form-data; name="file"; filename="x"\r\n\r\nhello',
            )
        self.addCleanup(lambda: [stream.close() for stream in opened])
        self.assertEqual(response.status_code, 422)
        self.assertTrue(opened)
        self.assertTrue(all(stream.closed for stream in opened))

    def test_unexpected_service_exception_is_sanitized(self):
        def fail(*_args, **_kwargs) -> AskResponse:
            raise RuntimeError("fake-provider-secret")

        with patch.object(self.services, "ask", side_effect=fail):
            response = self.client.post(
                "/ask", headers=AUTH, json={"request_id": str(uuid4()), "text": "hello"}
            )
        self.assertEqual(response.status_code, 500)
        self.assertNotIn("fake-provider-secret", response.text)
        self.assertEqual(response.json()["error"]["code"], "internal_error")

    def test_malformed_multipart_and_wrong_fields_are_sanitized_and_closed(self):
        with self.assertLogs("python_multipart.multipart", level="WARNING"):
            response = self.client.post(
                "/transcribe",
                headers={
                    **AUTH,
                    "Content-Type": "multipart/form-data; boundary=expected",
                },
                content=b"--wrong-secret-boundary\r\n",
            )
        self.assertEqual(response.status_code, 422)
        self.assertNotIn("secret", response.text)
        for fields in (
            {"request_id": "not-a-uuid"},
            {"request_id": str(uuid4()), "extra": "value"},
        ):
            response = self.client.post(
                "/transcribe",
                headers=AUTH,
                data=fields,
                files={"file": ("test.wav", b"x", "audio/wav")},
            )
            self.assertEqual(response.status_code, 422)
        self.assertEqual(self.services.seen, [])

    def test_file_limit_is_distinct_from_bounded_multipart_envelope(self):
        response = self.client.post(
            "/transcribe",
            headers=AUTH,
            data={"request_id": str(uuid4())},
            files={"file": ("test.wav", b"x" * 2097153, "audio/wav")},
        )
        self.assertEqual(response.status_code, 413)
        self.assertEqual(self.services.seen, [])

    def test_duplicate_authorization_headers_are_rejected(self):
        response = self.client.get(
            "/healthz",
            headers=[
                ("Authorization", f"Bearer {TOKEN}"),
                ("Authorization", f"Bearer {TOKEN}"),
            ],
        )
        self.assertEqual(response.status_code, 401)

    def test_body_limit_covers_streamed_data_not_only_content_length(self):
        response = self.client.post(
            "/ask",
            headers={**AUTH, "Content-Type": "application/json"},
            content=iter([b"x" * 20000] * 4),
        )
        self.assertEqual(response.status_code, 413)
        self.assertEqual(response.json()["error"]["code"], "invalid_input")
        self.assertEqual(self.services.seen, [])

    def test_authenticated_unknown_route_and_method_use_sanitized_envelope(self):
        for path, status in (("/private-secret-path", 404), ("/ask", 405)):
            response = self.client.get(path, headers=AUTH)
            self.assertEqual(response.status_code, status)
            self.assertEqual(set(response.json()), {"error"})
            self.assertEqual(response.json()["error"]["code"], "invalid_input")
            self.assertNotIn("secret", response.text)
            self.assertNotIn("detail", response.json())
            self.assertEqual(self.client.get(path).status_code, 401)
