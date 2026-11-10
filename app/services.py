"""One active operation, real pipeline/local voice, and sanitized failure metadata."""

import sqlite3
import threading
import time
from contextlib import closing
from pathlib import Path

from app.config import Settings
from app.operations import Stopped
from app.pipeline import Pipeline
from app.request_log import record
from app.schemas import ErrorCode, HealthResponse
from app.transcribe import MODEL_SHA256, LocalTranscriber, VoiceError

# Accepted pre-registration cancellations never expire or evict each other.
# Limit unmatched UUIDs per process; registration consumes a pending slot.
MAX_PENDING_CANCELS = 1024


class ServiceError(Exception):
    def __init__(self, code: ErrorCode, status: int, message: str):
        super().__init__(message)
        self.code, self.status = code, status


class RealServices:
    def __init__(
        self,
        settings: Settings,
        data_dir: Path,
        model_path: Path | None,
        *,
        pipeline=None,
        transcriber=None,
    ):
        self.settings = settings
        self.pipeline = pipeline or Pipeline(settings, data_dir)
        self.voice = transcriber or LocalTranscriber(
            model_path, seconds=settings.defaults["budgets_seconds"]["transcription"]
        )
        self._lock = self.pipeline.finalization_lock
        self._active: tuple[str, threading.Event] | None = None
        self._cancelled: set[str] = set()
        self._pending_cancels: set[str] = set()
        self._closed = False

    @property
    def busy(self):
        with self._lock:
            return self._active is not None

    def status(self) -> HealthResponse:
        settings = self.settings
        providers = {}
        for stage, provider, key in (
            (
                "jev",
                settings.jev_provider,
                settings.openrouter_api_key
                if settings.jev_provider == "openrouter"
                else settings.typesafe_api_key,
            ),
            (
                "claude",
                settings.claude_provider,
                settings.openrouter_api_key
                if settings.claude_provider == "openrouter"
                else settings.anthropic_api_key,
            ),
        ):
            providers[stage] = {
                "provider": provider,
                "configured": bool(key.get_secret_value().strip()),
                "supported": settings.defaults["profiles"][stage][provider][
                    "supported"
                ],
            }
        return HealthResponse(
            index_ready=True,
            providers=providers,
            voice=self.voice.status(),
            operations={"ask": True, "transcribe": True},
        )

    def _used(self, request_id):
        if not self.pipeline.paths.logs.exists():
            return False
        with closing(sqlite3.connect(self.pipeline.paths.logs)) as conn:
            if not conn.execute(
                "select 1 from sqlite_master where type='table' and name='requests'"
            ).fetchone():
                return False
            return (
                conn.execute(
                    "select 1 from requests where request_id=?", (request_id,)
                ).fetchone()
                is not None
            )

    def _begin(self, request_id, cancel, operation):
        with self._lock:
            if self._used(request_id):
                raise ServiceError(
                    "invalid_input", 409, "Request ID has already been used."
                )
            # A duplicate of the active UUID belongs to its original operation;
            # never preemptively consume that operation's one log row.
            if self._active is not None and self._active[0] == request_id:
                raise ServiceError("busy", 409, "This request is already active.")
            if request_id in self._pending_cancels:
                self._pending_cancels.remove(request_id)
                self._cancelled.add(request_id)
                cancel.set()
            error = None
            if self._closed:
                error = ServiceError("not_available", 503, "Backend is shutting down.")
            elif self._active is not None:
                error = ServiceError("busy", 409, "Another operation is still active.")
            if error is not None:
                record(
                    self.pipeline.paths.logs,
                    request_id,
                    {
                        "operation": operation,
                        "verdict": "ERROR",
                        "reasons": [error.code],
                        "timings_ms": {},
                        "usage": [],
                        "config_hash": self.settings.config_hash,
                    },
                )
                raise error
            self._active = (request_id, cancel)

    def _finish(self, budget):
        def release():
            if budget is not None:
                for pending in budget.pending:
                    pending.wait()
            with self._lock:
                self._active = None

        if budget is not None and any(not done.is_set() for done in budget.pending):
            threading.Thread(target=release, daemon=True).start()
        else:
            release()

    def ask(
        self,
        text: str,
        *,
        request_id: str,
        cancel: threading.Event,
        vehicle: str | None = None,
        job: str | None = None,
    ):
        # An unknown context is the caller's input error: refused before the busy lease, the
        # request-ID check or any log row, and the message never echoes the value.
        problem = self.pipeline.context_error(vehicle, job)
        if problem is not None:
            raise ServiceError("invalid_input", 422, problem)
        self._begin(request_id, cancel, "ask")
        try:
            return self.pipeline.ask(
                text, request_id=request_id, cancel=cancel, vehicle=vehicle, job=job
            )
        finally:
            self._finish(self.pipeline.budget)

    def transcribe(self, wav: bytes, *, request_id: str, cancel: threading.Event):
        self._begin(request_id, cancel, "transcribe")
        started = time.monotonic()
        verdict = "ERROR"
        reason = "internal_error"
        try:
            result = self.voice.transcribe(wav, request_id=request_id, cancel=cancel)
            verdict = "TRANSCRIBED"
            reason = ""
            return result
        except VoiceError as error:
            reason = error.code
            raise ServiceError(
                error.code,
                503
                if error.configuration
                else 500
                if error.code == "internal_error"
                else 422,
                str(error),
            ) from None
        except Stopped as error:
            reason = "cancelled" if error.cancelled else "deadline"
            raise ServiceError(
                "cancelled" if error.cancelled else "internal_error",
                409 if error.cancelled else 500,
                str(error),
            ) from None
        finally:
            try:
                with self._lock:
                    if cancel.is_set():
                        verdict, reason = "ERROR", "cancelled"
                    elif (
                        self.voice.budget is not None
                        and time.monotonic() >= self.voice.budget.deadline
                    ):
                        verdict, reason = "ERROR", "deadline"
                    record(
                        self.pipeline.paths.logs,
                        request_id,
                        {
                            "operation": "transcribe",
                            "verdict": verdict,
                            "reasons": [reason] if reason else [],
                            "timings_ms": {
                                "total": (time.monotonic() - started) * 1000
                            },
                            "model": "base.en",
                            "expected_model_sha256": MODEL_SHA256,
                            "config_hash": self.settings.config_hash,
                            "usage": [],
                        },
                    )
                    if reason in {"cancelled", "deadline"}:
                        raise ServiceError(
                            "cancelled" if reason == "cancelled" else "internal_error",
                            409 if reason == "cancelled" else 500,
                            "Operation cancelled."
                            if reason == "cancelled"
                            else "Operation deadline exceeded.",
                        )
            finally:
                self._finish(self.voice.budget)

    def cancel(self, request_id: str) -> bool:
        with self._lock:
            if request_id in self._cancelled or request_id in self._pending_cancels:
                return True
            # A logged final result is immutable, even while a late worker keeps
            # the busy lease. Never acknowledge a new cancellation after commit.
            if self._used(request_id):
                return False
            if self._active is not None and self._active[0] == request_id:
                self._active[1].set()
                self._cancelled.add(request_id)
                return True
            if self._closed or len(self._pending_cancels) >= MAX_PENDING_CANCELS:
                return False
            self._pending_cancels.add(request_id)
            return True

    def close(self):
        with self._lock:
            self._closed = True
            if self._active is not None:
                self._active[1].set()
