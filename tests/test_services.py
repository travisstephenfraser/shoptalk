import json
import sqlite3
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.config import ConfigurationRequired, load_settings
from app.pipeline import Pipeline
from app.server import create_app
from app.services import RealServices
from app.transcribe import LocalTranscriber
from tests.test_pipeline import FakeClaude, FakeJev
from tests.test_transcribe import wav

TOKEN = "d" * 64
AUTH = {"Authorization": "Bearer " + TOKEN}


class LiveBoundaryOfflineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings = load_settings(environ={}).model_copy(
            update={"session_token": SecretStr(TOKEN)}
        )
        self.j, self.c = FakeJev(), FakeClaude()
        self.pipeline = Pipeline(
            self.settings, Path(self.temp.name), clients=lambda: (self.j, self.c)
        )
        self.j.pick = "5. Fit new pads and torque"
        self.services = RealServices(
            self.settings, Path(self.temp.name), None, pipeline=self.pipeline
        )
        self.client = TestClient(create_app(self.settings, self.services))
        self.addCleanup(self.client.close)

    def ask(self, id=None):
        return self.client.post(
            "/ask",
            headers=AUTH,
            json={
                "request_id": id or str(uuid4()),
                "text": "rear bracket torque on the Tarn sedan",
            },
        )

    def requests_logged(self):
        logs = self.pipeline.paths.logs
        if not logs.exists():
            return 0
        with closing(sqlite3.connect(logs)) as conn:
            return conn.execute("select count(*) from requests").fetchone()[0]

    def test_unknown_vehicle_and_job_rejected(self):
        for context in (
            {"vehicle": "Zephyr van"},
            {"vehicle": "all vehicles"},
            {"vehicle": "TARN SEDAN"},
            {"job": "no-such-document"},
            {"vehicle": "Tarn sedan", "job": "../corpus/front-brake-pads"},
        ):
            with self.subTest(context=context):
                response = self.client.post(
                    "/ask",
                    headers=AUTH,
                    json={"request_id": str(uuid4()), "text": "rear bracket torque", **context},
                )
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json()["error"]["code"], "invalid_input")
                for value in context.values():
                    self.assertNotIn(value, response.text)
        self.assertEqual(self.j.calls + self.c.calls, [])
        self.assertEqual(self.requests_logged(), 0)
        # A rejected context holds no lease: the next request runs.
        self.assertFalse(self.services.busy)
        self.assertEqual(self.ask().status_code, 200)

    def test_context_reaches_the_pipeline_and_is_echoed(self):
        response = self.client.post(
            "/ask",
            headers=AUTH,
            json={
                "request_id": str(uuid4()),
                "text": "rear bracket torque",
                "vehicle": "Tarn sedan",
                "job": "rear-brake-pads",
            },
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual((body["vehicle"], body["job"]), ("Tarn sedan", "rear-brake-pads"))
        self.assertIsNotNone(body["debug"])
        with patch.object(self.pipeline, "ask", wraps=self.pipeline.ask) as ask:
            self.ask()
        self.assertEqual(
            (ask.call_args.kwargs["vehicle"], ask.call_args.kwargs["job"]), (None, None)
        )

    def test_real_status_typed_none_and_configuration_fail_honestly(self):
        health = self.client.get("/healthz", headers=AUTH).json()
        self.assertTrue(health["index_ready"])
        self.assertTrue(health["operations"]["ask"])
        self.assertFalse(health["voice"]["available"])
        real = RealServices(self.settings, Path(self.temp.name) / "missing-keys", None)
        with TestClient(create_app(self.settings, real)) as client:
            response = client.post(
                "/ask",
                headers=AUTH,
                json={"request_id": str(uuid4()), "text": "weather zeppelin"},
            )
            self.assertEqual(response.json()["verdict"], "NONE")
            response = client.post(
                "/ask",
                headers=AUTH,
                json={"request_id": str(uuid4()), "text": "rear bracket torque"},
            )
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json()["error"]["code"], "configuration_required")
            response = client.post(
                "/transcribe",
                headers=AUTH,
                data={"request_id": str(uuid4())},
                files={"file": ("q.wav", wav(), "audio/wav")},
            )
            self.assertEqual(response.status_code, 503)

    def test_late_configuration_failure_preserves_already_known_usage(self):
        self.pipeline.clients = None
        with (
            patch("app.pipeline.make_jev_client", return_value=self.j),
            patch(
                "app.pipeline.make_claude_client",
                side_effect=ConfigurationRequired("missing"),
            ),
        ):
            response = self.ask()
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["verdict"], "ERROR")
        self.assertEqual(body["error"]["code"], "configuration_required")
        self.assertEqual(body["usage"][0]["cost_usd"], 0.001)

    def test_concurrent_work_cancel_is_idempotent_and_wrong_id_cannot_cancel(self):
        entered = threading.Event()
        release = threading.Event()

        def block():
            entered.set()
            release.wait(2)

        self.c.on_call = block
        request_id = str(uuid4())
        with ThreadPoolExecutor(max_workers=1) as executor:
            pending = executor.submit(self.ask, request_id)
            self.assertTrue(entered.wait(1))
            self.assertEqual(self.ask().status_code, 409)
            wrong = self.client.post(
                "/cancel", headers=AUTH, json={"request_id": str(uuid4())}
            ).json()
            self.assertTrue(wrong["cancelled"])  # reserved for that UUID only
            active = self.services._active
            self.assertIsNotNone(active)
            assert active is not None
            self.assertFalse(active[1].is_set())
            for _ in range(2):
                self.assertTrue(
                    self.client.post(
                        "/cancel", headers=AUTH, json={"request_id": request_id}
                    ).json()["cancelled"]
                )
            response = pending.result(timeout=1)
            self.assertTrue(response.json()["cancelled"])
            self.assertEqual(
                self.ask().status_code, 409
            )  # late paid worker still owns lease
            release.set()
        for _ in range(100):
            if not self.services.busy:
                break
            time.sleep(0.01)
        self.assertFalse(self.services.busy)
        self.assertEqual(len(self.j.calls), 1)
        self.assertEqual(
            self.ask(request_id).status_code, 409
        )  # no replay or second log
        with closing(sqlite3.connect(self.pipeline.paths.logs)) as conn:
            rows = conn.execute("select metadata from requests").fetchall()
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(json.loads(r[0])["reasons"] == ["busy"] for r in rows), 2)
        self.assertTrue(all("rear bracket torque" not in row[0] for row in rows))

    def test_cancel_before_ask_registration_survives_barrier_without_model_stages(self):
        request_id = str(uuid4())
        entered = threading.Event()
        release = threading.Event()
        begin = self.services._begin

        def before_registration(*args):
            entered.set()
            if not release.wait(3):
                raise AssertionError("registration barrier timed out")
            return begin(*args)

        with (
            patch.object(self.services, "_begin", side_effect=before_registration),
            ThreadPoolExecutor(max_workers=1) as executor,
        ):
            pending = executor.submit(self.ask, request_id)
            try:
                self.assertTrue(entered.wait(1))
                acknowledgements = [
                    self.client.post(
                        "/cancel", headers=AUTH, json={"request_id": request_id}
                    ).json()["cancelled"]
                    for _ in range(2)
                ]
            finally:
                release.set()
            response = pending.result(timeout=2)
        self.assertEqual(acknowledgements, [True, True])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["verdict"], "ERROR")
        self.assertTrue(response.json()["cancelled"])
        self.assertEqual(self.j.calls + self.c.calls, [])
        self.assertFalse(self.services.busy)
        self.assertEqual(self.ask(request_id).status_code, 409)
        self.assertTrue(self.services.cancel(request_id))
        with closing(sqlite3.connect(self.pipeline.paths.logs)) as conn:
            rows = conn.execute("select metadata from requests").fetchall()
        self.assertEqual(len(rows), 1)
        self.assertEqual(json.loads(rows[0][0])["reasons"], ["cancelled"])

    def test_cancel_before_transcribe_registration_never_loads_or_invokes_native_model(
        self,
    ):
        request_id = str(uuid4())
        path = Path(self.temp.name) / "fixture-model"
        path.write_bytes(b"fixture")
        model_calls = []

        class Model:
            def transcribe(self, pcm, *, abort_callback):
                model_calls.append("native")
                return [type("Segment", (), {"text": "editable only"})()]

        def factory(path):
            model_calls.append("load")
            return Model()

        self.services.voice = LocalTranscriber(path, model_factory=factory)
        entered, release = threading.Event(), threading.Event()
        begin = self.services._begin

        def before_registration(*args):
            entered.set()
            if not release.wait(3):
                raise AssertionError("registration barrier timed out")
            return begin(*args)

        def transcribe():
            return self.client.post(
                "/transcribe",
                headers=AUTH,
                data={"request_id": request_id},
                files={"file": ("private.wav", wav(), "audio/wav")},
            )

        with (
            patch.object(self.services, "_begin", side_effect=before_registration),
            ThreadPoolExecutor(max_workers=1) as executor,
        ):
            pending = executor.submit(transcribe)
            try:
                self.assertTrue(entered.wait(1))
                acknowledged = self.client.post(
                    "/cancel", headers=AUTH, json={"request_id": request_id}
                ).json()["cancelled"]
            finally:
                release.set()
            response = pending.result(timeout=2)
        self.assertTrue(acknowledged)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "cancelled")
        self.assertEqual(model_calls, [])
        self.assertEqual(self.j.calls + self.c.calls, [])
        self.assertFalse(self.services.busy)
        with closing(sqlite3.connect(self.pipeline.paths.logs)) as conn:
            rows = conn.execute("select metadata from requests").fetchall()
        self.assertEqual(len(rows), 1)
        self.assertEqual(json.loads(rows[0][0])["reasons"], ["cancelled"])
        self.assertNotIn("private", rows[0][0])

    def test_pending_cancel_is_bounded_without_eviction_and_does_not_cancel_other_ids(
        self,
    ):
        first, second, third = (str(uuid4()) for _ in range(3))
        with patch("app.services.MAX_PENDING_CANCELS", 2, create=True):
            self.assertTrue(self.services.cancel(first))
            self.assertTrue(self.services.cancel(second))
            self.assertTrue(self.services.cancel(first))
            self.assertFalse(self.services.cancel(third))
            result = self.ask(first).json()
            self.assertEqual(result["verdict"], "ERROR")
            self.assertTrue(result["cancelled"])
            self.assertTrue(self.services.cancel(third))
        self.assertEqual(self.j.calls + self.c.calls, [])
        other = str(uuid4())
        self.assertEqual(self.ask(other).json()["verdict"], "PASS")
        self.assertFalse(self.services.cancel(other))
        self.assertTrue(self.services.cancel(first))
        self.services.close()
        self.assertFalse(self.services.cancel(str(uuid4())))

    def test_transcription_does_not_ask_and_shutdown_rejects_new_work(self):
        model_path = Path(self.temp.name) / "fake-native-model"
        model_path.write_bytes(b"fixture")

        class Model:
            def transcribe(self, pcm, *, abort_callback):
                return [type("Segment", (), {"text": "editable only"})()]

        self.services.voice = LocalTranscriber(
            model_path, model_factory=lambda p: Model()
        )
        response = self.client.post(
            "/transcribe",
            headers=AUTH,
            data={"request_id": str(uuid4())},
            files={"file": ("q.wav", wav(), "audio/wav")},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["heard"], "editable only")
        self.assertEqual(self.j.calls + self.c.calls, [])
        self.services.close()
        response = self.ask()
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["error"]["code"], "not_available")

    def test_voice_validation_failure_gets_exactly_one_metadata_record_without_audio(
        self,
    ):
        request_id = str(uuid4())
        response = self.client.post(
            "/transcribe",
            headers=AUTH,
            data={"request_id": request_id},
            files={"file": ("private.wav", b"private-audio-content", "audio/wav")},
        )
        self.assertEqual(response.status_code, 422)
        with closing(sqlite3.connect(self.pipeline.paths.logs)) as conn:
            record = conn.execute(
                "select metadata from requests where request_id=?", (request_id,)
            ).fetchone()[0]
        self.assertEqual(json.loads(record)["operation"], "transcribe")
        self.assertNotIn("private", record)
        self.assertNotIn("audio-content", response.text)

    def test_cancel_and_final_log_have_one_linearization_boundary(self):
        from app.request_log import record

        for operation in ("ask", "transcribe"):
            with self.subTest(operation=operation):
                request_id = str(uuid4())
                entered, release, cancelling = (
                    threading.Event(),
                    threading.Event(),
                    threading.Event(),
                )

                def blocked_record(*args, entered=entered, release=release):
                    entered.set()
                    if not release.wait(2):
                        raise AssertionError("log barrier timed out")
                    return record(*args)

                def cancel(cancelling=cancelling, request_id=request_id):
                    cancelling.set()
                    return self.services.cancel(request_id)

                def run(operation=operation, request_id=request_id):
                    if operation == "ask":
                        return self.ask(request_id)
                    from app.schemas import TranscriptionResponse

                    with patch.object(
                        self.services.voice,
                        "transcribe",
                        return_value=TranscriptionResponse(
                            request_id=request_id,
                            heard="editable fixture",
                            timings_ms={},
                        ),
                    ):
                        return self.client.post(
                            "/transcribe",
                            headers=AUTH,
                            data={"request_id": request_id},
                            files={"file": ("q.wav", wav(), "audio/wav")},
                        )

                target = (
                    "app.pipeline.record"
                    if operation == "ask"
                    else "app.services.record"
                )
                with (
                    patch(target, side_effect=blocked_record),
                    ThreadPoolExecutor(max_workers=2) as executor,
                ):
                    response_future = executor.submit(run)
                    self.assertTrue(entered.wait(1))
                    cancelled_future = executor.submit(cancel)
                    self.assertTrue(cancelling.wait(1))
                    time.sleep(0.03)
                    blocked = not cancelled_future.done()
                    release.set()
                    response = response_future.result(timeout=2)
                    accepted = cancelled_future.result(timeout=2)
                self.assertTrue(
                    blocked, "cancel must not acknowledge during final log commit"
                )
                self.assertFalse(accepted)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(self.ask(request_id).status_code, 409)
                with closing(sqlite3.connect(self.pipeline.paths.logs)) as conn:
                    rows = conn.execute(
                        "select metadata from requests where request_id=?",
                        (request_id,),
                    ).fetchall()
                self.assertEqual(len(rows), 1)
                self.assertEqual(
                    json.loads(rows[0][0])["verdict"],
                    "PASS" if operation == "ask" else "TRANSCRIBED",
                )

    def test_cancel_accepted_after_verifier_before_finalization_clears_pass_and_logs_error(
        self,
    ):
        request_id = str(uuid4())
        original = self.j.call

        def call(request, *, budget=None):
            reply = original(request, budget=budget)
            if "responsive" in request["questions"]:
                # Last successful model reply is retained even when cancelled.
                self.assertTrue(self.services.cancel(request_id))
            return reply

        with patch.object(self.j, "call", side_effect=call):
            response = self.ask(request_id).json()
        self.assertTrue(response["cancelled"])
        self.assertEqual(response["verdict"], "ERROR")
        self.assertEqual(response["answer"], "")
        self.assertEqual(len(response["usage"]), 3)
        self.assertEqual(response["usage"][-1]["cost_usd"], 0.001)
        with closing(sqlite3.connect(self.pipeline.paths.logs)) as conn:
            row = json.loads(
                conn.execute(
                    "select metadata from requests where request_id=?", (request_id,)
                ).fetchone()[0]
            )
        self.assertEqual(row["verdict"], "ERROR")

    def test_late_cancel_during_final_citation_build_cannot_log_or_deliver_pass(self):
        from app.schemas import Citation

        request_id = str(uuid4())
        validate = Citation.model_validate
        accepted = []

        def cancel_then_validate(value, **kwargs):
            accepted.append(self.services.cancel(request_id))
            return validate(value, **kwargs)

        with patch.object(Citation, "model_validate", side_effect=cancel_then_validate):
            response = self.ask(request_id).json()
        self.assertEqual(accepted, [True])
        self.assertEqual(response["verdict"], "ERROR")
        self.assertTrue(response["cancelled"])
        self.assertEqual(response["answer"], "")
        self.assertEqual(response["citations"], [])
        self.assertEqual(response["usage"][-1]["cost_usd"], 0.001)
        with closing(sqlite3.connect(self.pipeline.paths.logs)) as conn:
            metadata = json.loads(
                conn.execute(
                    "select metadata from requests where request_id=?", (request_id,)
                ).fetchone()[0]
            )
        self.assertEqual(metadata["verdict"], "ERROR")

    def test_transcription_checks_cancel_and_deadline_at_finalization(self):
        from app.operations import Budget
        from app.schemas import TranscriptionResponse

        for stop in ("cancel", "deadline"):
            with self.subTest(stop=stop):
                request_id = str(uuid4())

                def transcribe(_wav, *, request_id, cancel, stop=stop):
                    self.services.voice.budget = Budget(
                        cancel, 0 if stop == "deadline" else 1
                    )
                    if stop == "cancel":
                        self.assertTrue(self.services.cancel(request_id))
                    return TranscriptionResponse(
                        request_id=request_id, heard="do not deliver", timings_ms={}
                    )

                with patch.object(
                    self.services.voice, "transcribe", side_effect=transcribe
                ):
                    response = self.client.post(
                        "/transcribe",
                        headers=AUTH,
                        data={"request_id": request_id},
                        files={"file": ("q.wav", wav(), "audio/wav")},
                    )
                self.assertEqual(response.status_code, 409 if stop == "cancel" else 500)
                self.assertNotIn("do not deliver", response.text)
                with closing(sqlite3.connect(self.pipeline.paths.logs)) as conn:
                    metadata = json.loads(
                        conn.execute(
                            "select metadata from requests where request_id=?",
                            (request_id,),
                        ).fetchone()[0]
                    )
                self.assertEqual(metadata["verdict"], "ERROR")
                self.assertEqual(
                    metadata["reasons"],
                    ["cancelled" if stop == "cancel" else "deadline"],
                )


class ServiceRaceTests(unittest.TestCase):
    """Codex backend review P2s: one log row per request ID, and no severity after cancel."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings = load_settings(environ={})
        self.j, self.c = FakeJev(), FakeClaude()
        self.pipeline = Pipeline(
            self.settings, Path(self.temp.name), clients=lambda: (self.j, self.c)
        )
        self.services = RealServices(
            self.settings, Path(self.temp.name), None, pipeline=self.pipeline
        )
        self.addCleanup(self.services.close)

    def rows(self):
        with closing(sqlite3.connect(self.pipeline.paths.logs)) as conn:
            return [
                (r[0], json.loads(r[1]))
                for r in conn.execute("select request_id, metadata from requests")
            ]

    def test_refusal_never_takes_an_active_request_row(self):
        request_id = str(uuid4())
        with self.services._lock:
            self.services._active = (request_id, threading.Event())
        self.services.record_refusal(request_id, "ask", "not_in_script")
        with self.services._lock:
            self.services._active = None
        # The original operation still writes its own one terminal row.
        from app.request_log import record

        record(
            self.pipeline.paths.logs,
            request_id,
            {"operation": "ask", "verdict": "PASS", "reasons": [], "usage": []},
        )
        self.assertEqual(
            [(i, m["verdict"]) for i, m in self.rows()], [(request_id, "PASS")]
        )

    def test_severity_never_commits_after_cancel(self):
        from app import jev
        from app.services import ServiceError

        self.j.severity = "low"
        request_id = str(uuid4())
        real = jev.validate

        def cancelled_during(*args, **kwargs):
            self.assertTrue(self.services.cancel(request_id))
            return real(*args, **kwargs)

        with patch.object(jev, "validate", side_effect=cancelled_during):
            with self.assertRaises(ServiceError) as caught:
                self.services.classify_severity(
                    "how tight are the hub nuts", request_id=request_id
                )
        self.assertEqual(caught.exception.code, "cancelled")
        ((logged_id, meta),) = self.rows()
        self.assertEqual(
            (logged_id, meta["verdict"], meta["reasons"]),
            (request_id, "ERROR", ["cancelled"]),
        )
        # A malformed reply still reads as high and unclassified, not an error.
        self.j.invalid = True
        self.assertEqual(
            self.services.classify_severity("how tight", request_id=str(uuid4())),
            ("high", False),
        )
