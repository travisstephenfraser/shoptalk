"""One active operation, real pipeline/local voice, and sanitized failure metadata."""

import re
import sqlite3
import threading
import time
from contextlib import closing
from pathlib import Path

from app import db, gates, jev, retrieve
from app.config import ConfigurationRequired, Settings, make_jev_client
from app.glossary import Glossary
from app.glossary import load as load_glossary
from app.operations import Budget, Stopped
from app.pipeline import Pipeline
from app.request_log import record
from app.schemas import ErrorCode, HealthResponse, Severity, UsageEntry
from app.transcribe import MODEL_SHA256, LocalTranscriber, NoSpeech, VoiceError

# Accepted pre-registration cancellations never expire or evict each other.
# Limit unmatched UUIDs per process; registration consumes a pending slot.
MAX_PENDING_CANCELS = 1024


class ServiceError(Exception):
    def __init__(self, code: ErrorCode, status: int, message: str):
        super().__init__(message)
        self.code, self.status = code, status


class NoSpeechError(ServiceError):
    """The sidecar's unchanged 422; the web route answers it as a 200 no-speech outcome."""

    def __init__(self, message: str, timings_ms: dict[str, float]):
        super().__init__("invalid_input", 422, message)
        self.timings_ms = timings_ms


CONFIGURATION_MESSAGE = (
    "Selected exact provider profile or credentials require configuration."
)


class RealServices:
    def __init__(
        self,
        settings: Settings,
        data_dir: Path,
        model_path: Path | None,
        *,
        pipeline=None,
        transcriber=None,
        glossary: Glossary | None = None,
    ):
        self.settings = settings
        self.glossary = glossary if glossary is not None else load_glossary()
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
        except NoSpeech as error:
            verdict, reason = "NO_SPEECH", ""
            raise NoSpeechError(
                str(error), {"transcribe": (time.monotonic() - started) * 1000}
            ) from None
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

    def record_refusal(self, request_id: str, operation: str, reason: str) -> None:
        """One outcome-only row for a request refused before any work (no text, no usage)."""
        with self._lock:
            # An active request owns its one terminal row; a refused retry that shares its UUID
            # must not claim it first (Codex backend review P2).
            if self._used(request_id) or (
                self._active is not None and self._active[0] == request_id
            ):
                return
            record(
                self.pipeline.paths.logs,
                request_id,
                {
                    "operation": operation,
                    "verdict": "ERROR",
                    "reasons": [reason],
                    "timings_ms": {},
                    "usage": [],
                    "config_hash": self.settings.config_hash,
                },
            )

    def classify_severity(self, text: str, *, request_id: str) -> tuple[Severity, bool]:
        """One severity-only Jev call on the exact posted text, outside any board write.

        Same admission control as ask and transcribe, its own deadline, the reply validated before
        it is read, and a sanitised usage row. Any reply that cannot be trusted reads as
        ("high", False); a missing provider configuration is the existing 503.
        """
        cancel = threading.Event()
        self._begin(request_id, cancel, "severity")
        started = time.monotonic()
        seconds = self.settings.defaults["budgets_seconds"]
        budget = Budget(cancel, min(seconds["text_total"], 2 * seconds["jev_attempt"] + 1))
        usage: list[UsageEntry] = []
        verdict, reasons = "ERROR", ["model_error"]

        def entry(client, reply=None):
            return UsageEntry(
                stage="severity",
                provider=client.provider,
                requested_model=client.model,
                served_model=reply.model
                if reply is not None and reply.model == client.expected_model
                else None,
                input_tokens=reply.input_tokens if reply is not None else None,
                output_tokens=reply.output_tokens if reply is not None else None,
                cost_usd=reply.cost_usd if reply is not None else None,
            )

        try:
            try:
                client = (
                    self.pipeline.clients()[0]
                    if self.pipeline.clients is not None
                    else make_jev_client(self.settings)
                )
            except ConfigurationRequired:
                reasons = ["configuration_required"]
                raise ServiceError(
                    "configuration_required", 503, CONFIGURATION_MESSAGE
                ) from None
            request = jev.build_severity(text, self.pipeline.pick_prompt, model=client.model)
            try:
                reply = client.call(request, budget=budget)
            except (jev.Temporary, jev.Fatal, jev.Rejected, jev.Invalid, Stopped) as error:
                # Each attempt that was sent may have billed; its cost is unknown, not zero.
                usage.extend(entry(client) for _ in range(getattr(error, "attempts", 1)))
                if isinstance(error, Stopped):
                    reasons = ["cancelled" if error.cancelled else "deadline"]
                return "high", False
            usage.append(entry(client, reply))
            usage.extend(entry(client) for _ in range(reply.prior_attempts))
            try:
                jev.validate(
                    request, reply.answers, reply.model, expected_model=client.expected_model
                )
            except jev.Invalid:
                return "high", False
            verdict, reasons = "CLASSIFIED", []
            return jev.severity_of(reply.answers), True
        finally:
            try:
                with self._lock:
                    # Finalised under the shared lock, as Ask and Transcribe are: a cancel that
                    # landed before this point wins, and the post is not created.
                    stopped = cancel.is_set()
                    if stopped:
                        verdict, reasons = "ERROR", ["cancelled"]
                    record(
                        self.pipeline.paths.logs,
                        request_id,
                        {
                            "operation": "severity",
                            "verdict": verdict,
                            "reasons": reasons,
                            "timings_ms": {"total": (time.monotonic() - started) * 1000},
                            "usage": [u.model_dump() for u in usage],
                            "config_hash": self.settings.config_hash,
                            "prompt_hash": self.pipeline.pick_hash,
                        },
                    )
                    if stopped:
                        raise ServiceError("cancelled", 409, "Operation cancelled.")
            finally:
                self._finish(budget)

    # Read-only library: the shop's documents as the index holds them; never board text.
    def vehicles(self) -> list[str]:
        return sorted(self.pipeline.vehicles)

    def vocabulary(self) -> list[str]:
        return sorted(
            gates.part_vocabulary(self.pipeline.gate_vocab, self.pipeline.chunks)
        )

    def documents(self, *, vehicle: str | None = None, system: str | None = None):
        with closing(sqlite3.connect(self.pipeline.paths.index)) as conn:
            return db.list_documents(conn, vehicle=vehicle, system=system)

    def document(self, doc: str) -> dict:
        """One document's sections in their positional order; KeyError when it is not one."""
        chunks = sorted(
            (c for c in self.pipeline.chunks if c["doc"] == doc),
            key=lambda c: int(c["id"].rsplit("#", 1)[1]),
        )
        if not chunks:
            raise KeyError(doc)
        first = chunks[0]
        return {
            "doc": doc,
            "title": first["title"],
            "vehicle": first["vehicle"],
            "system": first["system"],
            "synthetic": bool(first["synthetic"]),
            "sections": [
                {"chunk_id": c["id"], "type": c["type"], "section": c["section"], "body": c["body"]}
                for c in chunks
            ],
        }

    def search(self, q: str, *, vehicle: str | None = None, limit: int = 20) -> dict:
        """Sections that match every content word (a word or its alias), then up to five related
        sections ranked by the any-word search, without the ones already listed."""
        groups: dict[str, list[str]] = {}
        searched_for: list[dict] = []
        for word in re.findall(r"[a-z0-9]+", q.lower()):
            if word not in retrieve.STOPWORDS and word not in groups:
                crew = self.glossary.terms.get(word, ())
                groups[word] = [word, *retrieve.ALIASES.get(word, ()), *crew]
                if crew:
                    searched_for.append({"term": word, "means": list(crew)})
        if not groups:
            return {
                "results": [],
                "related": [],
                "nothing_matched": True,
                "searched_for": [],
            }
        every = " AND ".join(
            "(" + " OR ".join(f'"{t}"' for t in group) + ")" for group in groups.values()
        )
        anyword = " OR ".join(f'"{t}"' for group in groups.values() for t in group)
        scope = "" if vehicle is None else "and (c.vehicle = ? or c.vehicle = 'all vehicles')"

        def hits(conn, query, k, exclude=()):
            rows = conn.execute(
                f"""
                select c.id, c.doc, c.section, c.synthetic,
                       snippet(chunks_fts, 1, '', '', '…', 16)
                from chunks_fts join chunks c on c.id = chunks_fts.id
                where chunks_fts match ? {scope}
                order by chunks_fts.rank
                """,
                (query,) if vehicle is None else (query, vehicle),
            ).fetchall()
            out = [
                {
                    "chunk_id": r[0],
                    "doc": r[1],
                    "section": r[2],
                    "snippet": r[4],
                    "synthetic": bool(r[3]),
                }
                for r in rows
                if r[0] not in exclude
            ]
            return out[:k]

        with closing(sqlite3.connect(self.pipeline.paths.index)) as conn:
            results = hits(conn, every, limit)
            related = hits(conn, anyword, 5, {h["chunk_id"] for h in results})
        return {
            "results": results,
            "related": related,
            "nothing_matched": not results,
            "searched_for": searched_for,
        }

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
