"""FTS shortlist → validated pick → quote or cited generation → blocking checks."""

import hashlib
import json
import re
import sqlite3
import threading
import time
from contextlib import closing
from pathlib import Path

from app import checks, claude, db, gates, jev, retrieve
from app.config import (
    ConfigurationRequired,
    Settings,
    make_claude_client,
    make_jev_client,
)
from app.operations import Budget, Stopped
from app.paths import DataPaths, resource_path
from app.prompts import load_pick
from app.request_log import record
from app.schemas import (
    AskResponse,
    BoardPointer,
    Candidate,
    Citation,
    DebugInfo,
    ErrorDetail,
    Source,
    StageCost,
    UsageEntry,
)

# Patrick's whole-job binding still uses his word lists; the context and ambiguity gates moved to
# app/gates.py with the versioned vocabulary in prompts/gates-v1.txt.
PARTS = frozenset(
    [
        "brake",
        "oil",
        "battery",
        "filter",
        "pad",
        "pads",
        "piston",
        "caliper",
        "rotor",
        "lug",
        "plug",
        "terminal",
        "bracket",
    ]
)
SIDES = frozenset(["front", "rear", "left", "right"])
# Whole-document quotation bypasses generation, so accept only positively named
# title components plus this small request vocabulary, not arbitrary body words.
WHOLE_JOB_WORDS = frozenset(
    [
        "walk",
        "through",
        "start",
        "finish",
        "end",
        "steps",
        "procedure",
        "replace",
        "replacement",
        "change",
        "install",
        "installation",
        "job",
        "please",
        "explain",
        "all",
        "entire",
        "full",
        "complete",
    ]
)


class Pipeline:
    def __init__(
        self,
        settings: Settings,
        data_dir: Path,
        *,
        corpus_dir: Path | None = None,
        systems_path: Path | None = None,
        clients=None,
        board=None,
    ):
        self.board = board
        self.finalization_lock = threading.Lock()
        self.settings = settings
        self.paths = DataPaths.create(data_dir)
        self.corpus = corpus_dir or resource_path("corpus")
        self.clients = clients
        files = sorted(self.corpus.glob("*.md"))
        self.corpus_hash = db.corpus_digest(self.corpus)
        # The bundled corpus gets the bundled map; a custom corpus gets a map only if asked.
        if systems_path is None and corpus_dir is None:
            systems_path = resource_path("prompts/systems-v1.json")
        raw_systems = systems_path.read_bytes() if systems_path is not None else None
        self.systems = (
            db.parse_systems(raw_systems, self.corpus)
            if raw_systems is not None
            else None
        )
        self.systems_hash = db.systems_digest(raw_systems)
        identity = (self.corpus_hash, db.INDEX_VERSION, self.systems_hash)
        # Rebuild only the explicitly application-owned index, never the log DB.
        # Build and close a disposable sibling before atomically replacing it.
        current = None
        if self.paths.index.exists():
            try:
                with closing(sqlite3.connect(self.paths.index)) as conn:
                    current = conn.execute(
                        "select hash, version, systems from corpus_identity"
                    ).fetchone()
            except sqlite3.Error:
                pass
        if current != identity:
            temporary = self.paths.root / "index-building.sqlite3"
            try:
                temporary.unlink(missing_ok=True)
                db.ingest(self.corpus, temporary, systems=self.systems)
                with closing(sqlite3.connect(temporary)) as conn, conn:
                    conn.execute(
                        "create table corpus_identity (hash text, version text, systems text)"
                    )
                    conn.execute(
                        "insert into corpus_identity values (?, ?, ?)", identity
                    )
                temporary.replace(self.paths.index)
            finally:
                temporary.unlink(missing_ok=True)
        with closing(sqlite3.connect(self.paths.index)) as conn:
            conn.row_factory = sqlite3.Row
            self.chunks = [dict(r) for r in conn.execute("select * from chunks")]
        self.synthetic = {c["doc"]: bool(c["synthetic"]) for c in self.chunks}
        # The context a request may run with: a concrete corpus vehicle (never "all vehicles") and
        # an existing document stem.
        self.vehicles = frozenset(
            c["vehicle"]
            for c in self.chunks
            if c["vehicle"] and c["vehicle"].lower() != "all vehicles"
        )
        self.documents = frozenset(c["doc"] for c in self.chunks)
        self.pick_prompt, self.pick_hash = load_pick(settings)
        self.answer_prompt = resource_path("prompts/answer-v1.txt").read_text()
        self.verify_prompt = json.loads(
            resource_path("prompts/verify-v1.json").read_text()
        )
        self.gate_vocab = gates.load_vocab()
        self.prompt_hash = hashlib.sha256(
            (
                json.dumps(self.pick_prompt, sort_keys=True)
                + self.answer_prompt
                + json.dumps(self.verify_prompt, sort_keys=True)
                + self.gate_vocab.text
            ).encode()
        ).hexdigest()
        self.budget: Budget | None = None

    def _whole_job_matches(self, text: str, chunk: dict) -> bool:
        def words(value):
            plurals = {
                "pads": "pad",
                "brakes": "brake",
                "filters": "filter",
                "batteries": "battery",
            }
            return {plurals.get(word, word) for word in retrieve.terms(value)}

        requested = words(text)
        title = words(chunk["title"])
        required = title & (PARTS | SIDES)
        return (
            bool(required)
            and required <= requested
            and requested <= (title | words(chunk["vehicle"]) | WHOLE_JOB_WORDS)
        )

    def context_error(self, vehicle: str | None, job: str | None) -> str | None:
        """Why this vehicle and job cannot be a request's context, or None when they can."""
        if vehicle is not None and vehicle not in self.vehicles:
            return "Vehicle is not a vehicle in the shop's documents."
        if job is not None and job not in self.documents:
            return "Job is not a document in the shop's documents."
        return None

    def _board_pointer(self, text, vehicle, job, reasons=None):
        """A metadata-only hint at an identical or related board thread; it may go stale.

        The request has no system field, so the system is the job document's (as a post's is when
        posted from a job), or None without a job."""
        system = None
        if job is not None:
            system = next(
                (c.get("system") or None for c in self.chunks if c["doc"] == job), None
            )
        try:
            found = self.board.identical(text, vehicle, job, system)
            identical = found is not None
            found = found or self.board.related(text, vehicle)
        except Exception:  # noqa: BLE001 - a hint never breaks the answer
            if reasons is not None:
                reasons.append("board_unavailable")
            return None
        if found is None:
            return None
        try:
            return BoardPointer(
                post_id=found["id"],
                severity=found["severity"],
                status=found["status"],
                identical=identical,
            )
        except Exception:  # noqa: BLE001
            return None

    def _source(self, chunk: dict) -> Source:
        text = claude.document(chunk)["source"]["data"]
        # The passage is "vehicle | title | heading" then the body; a client maps a Citation's
        # offsets into the body by subtracting where the body starts.
        offset = len(text) - len(chunk["body"])
        if text[offset:] != chunk["body"]:
            raise ValueError("passage text does not end with its section body")
        return Source(
            chunk_id=chunk["id"],
            document=chunk["doc"],
            section=chunk["section"],
            type=chunk["type"],
            text=text,
            synthetic=self.synthetic[chunk["doc"]],
            provenance=None
            if self.synthetic[chunk["doc"]]
            else "Unverified local document",
            vehicle=chunk["vehicle"],
            system=chunk.get("system") or "",
            section_body=chunk["body"],
            citation_offset=offset,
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
        """Answer `text`. `vehicle` is the chip (it filters retrieval and binds the gates); `job`
        is only echoed, never used for retrieval."""
        problem = self.context_error(vehicle, job)
        if problem is not None:
            raise ValueError(problem)
        started = time.monotonic()
        budget = Budget(cancel, self.settings.defaults["budgets_seconds"]["text_total"])
        self.budget = budget
        response = AskResponse(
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
            severity="high",
            vehicle=vehicle,
            job=job,
        )
        selected = []
        reasons = []
        draft_checks = []
        generation_index = None
        probabilities: dict[str, dict[str, float]] = {}
        shortlist_size = 0
        picked = None

        def timed(stage, function, ceiling=None):
            t = time.monotonic()
            try:
                return function() if ceiling is None else budget.call(function, ceiling)
            finally:
                response.timings_ms[stage] = (
                    response.timings_ms.get(stage, 0) + (time.monotonic() - t) * 1000
                )

        def usage(stage, client, reply, index=None):
            entry = UsageEntry(
                stage=stage,
                provider=client.provider,
                requested_model=client.model,
                served_model=reply.model
                if reply is not None and reply.model == client.expected_model
                else None,
                input_tokens=reply.input_tokens if reply is not None else None,
                output_tokens=reply.output_tokens if reply is not None else None,
                cost_usd=reply.cost_usd if reply is not None else None,
            )
            if index is None:
                response.usage.append(entry)
            else:
                response.usage[index] = entry
            return len(response.usage) - 1

        def pick_call(client, request, stage, label=None, tags=None):
            """A validated Jev call. Its probabilities go to debug under `label` (default the
            stage), with passage tags read back as chunk ids."""
            budget.check()
            index = usage(stage, client, None)
            try:
                reply = timed(
                    stage,
                    lambda: client.call(request, budget=budget),
                )
            except (
                jev.Temporary,
                jev.Fatal,
                jev.Rejected,
                jev.Invalid,
                Stopped,
            ) as error:
                for _ in range(max(0, error.attempts - 1)):
                    usage(
                        stage + "_prior_attempt",
                        client,
                        None,
                    )
                raise
            try:
                jev.validate(
                    request,
                    reply.answers,
                    reply.model,
                    expected_model=client.expected_model,
                )
            finally:
                # Retain billing even for an invalid reply, but interpret no
                # answer until the exact-model/probability validator passes.
                usage(stage, client, reply, index)
                for _ in range(reply.prior_attempts):
                    usage(stage + "_prior_attempt", client, None)
            # Read only after the validator passed.
            for name, answer in reply.answers.items():
                if "probabilities" in answer:
                    found = {
                        (tags or {}).get(k, k) if name == "passage" else k: float(v)
                        for k, v in answer["probabilities"].items()
                    }
                else:
                    found = {"noul": float(answer["noul"])}
                probabilities[f"{label or stage}.{name}"] = found
            budget.check()
            return reply.answers

        def quote(chunks, verdict):
            response.verdict = verdict
            response.sources = [self._source(c) for c in chunks]
            response.answer = "\n\n".join(c["body"] for c in chunks)
            response.citations = []
            for i, (c, s) in enumerate(zip(chunks, response.sources)):
                offset = s.text.index(c["body"])
                response.citations.append(
                    Citation(
                        source_id=c["id"],
                        document_index=i,
                        document_title=c["id"],
                        start_char_index=offset,
                        end_char_index=offset + len(c["body"]),
                        cited_text=c["body"],
                    )
                )

        try:
            budget.check()
            # A vehicle said in the question that is not the chip refuses before retrieval, so an
            # empty chip-filtered shortlist cannot hide the conflict.
            if gates.vehicle_conflict(text, self.chunks, vehicle):
                reasons.append("context_mismatch")
                return response
            with closing(sqlite3.connect(self.paths.index)) as conn:
                candidates = retrieve.shortlist(
                    conn,
                    text,
                    k=self.settings.defaults["retrieval"]["top_k"],
                    vehicle=vehicle,
                )
            shortlist_size = len(candidates)
            if not candidates:
                return response
            if self.clients is not None:
                jc, cc = self.clients()
            else:
                jc, cc = make_jev_client(self.settings), None
            request, tags = jev.build_ask(
                text, candidates, self.pick_prompt, shape="state", model=jc.model
            )
            answers = pick_call(jc, request, "pick", tags=tags)
            response.type = answers["type"]["choice"]
            response.severity = jev.severity_of(answers)
            chosen = answers["passage"]["choice"]
            if (
                response.type == "other"
                or chosen == "none"
                or answers["answerable"]["noul"]
                < self.settings.defaults["thresholds"]["answerable"]
            ):
                reasons.append("no_answerable_source")
                return response
            chunk = next(c for c in candidates if c["id"] == tags[chosen])
            selected = [chunk["id"]]
            picked = chunk["id"]
            # Applicability runs before hazard or whole-job quotation and before generation.
            gate = gates.check(
                text, chunk, self.chunks, self.gate_vocab, vehicle=vehicle
            )
            if not gate.ok:
                reasons.append(gate.reason)
                # Ambiguity with candidates offers a chooser; a vetoed ambiguity has none and
                # stays a plain NONE.
                if gate.reason == "ambiguous_job":
                    response.candidates = [Candidate(**c) for c in gate.candidates]
                return response
            document = [c for c in self.chunks if c["doc"] == chunk["doc"]]
            warnings = [c["body"] for c in document if c["type"] == "hazard"]
            # Only a corpus hazard takes the safety quote. Jev's hazard label on any other chunk
            # is a disagreement, refused before any definitive quote (Codex backend review P1).
            if response.type == "hazard" and chunk["type"] != "hazard":
                reasons.append("hazard_type_mismatch")
                return response
            if chunk["type"] == "hazard":
                quote([chunk], "QUOTED")
                response.warnings = warnings
                return response
            if (
                response.type == "task"
                and re.search(
                    r"walk\s+me\s+through|from\s+start|steps|procedure|how\b.*\b(?:replace|change|install)\b",
                    text,
                    re.IGNORECASE,
                )
                and not (
                    set(retrieve.terms(text))
                    & {
                        "piston",
                        "caliper",
                        "bracket",
                        "rotor",
                        "lug",
                        "plug",
                        "terminal",
                    }
                )
            ):
                if not self._whole_job_matches(text, chunk):
                    reasons.append("whole_job_context_mismatch")
                    return response
                steps = sorted(
                    (c for c in document if c["type"] == "step"),
                    key=lambda c: int(c["id"].rsplit("#", 1)[1]),
                )
                if not steps:
                    reasons.append("no_ordered_steps")
                    return response
                selected = [c["id"] for c in steps]
                quote(steps, "QUOTED")
                response.warnings = warnings
                return response
            if cc is None:
                cc = make_claude_client(self.settings)
            source = self._source(chunk)
            evidence = [{"id": chunk["id"], "text": source.text}]
            failure = []
            nonresponsive = False
            for attempt in range(2):
                budget.check()
                system = self.answer_prompt + (
                    "\nPrevious draft blocked: " + ", ".join(failure) if attempt else ""
                )
                body = claude.whole_corpus_body(
                    text,
                    [chunk],
                    system,
                    max_tokens=self.settings.defaults["max_output_tokens"],
                )
                generation_index = usage("generate", cc, None)
                completion = timed(
                    "generate",
                    lambda body=body: cc.complete(body, budget=budget),
                    budget.remaining(
                        self.settings.defaults["budgets_seconds"]["claude"]
                    ),
                )
                usage("generate", cc, completion, generation_index)
                if completion.model != cc.expected_model:
                    raise claude.Failed("Unexpected exact served model.")
                budget.check()
                nonresponsive = False
                if (
                    completion.content
                    and all(
                        isinstance(b, dict)
                        and b.get("type") == "text"
                        and isinstance(b.get("text"), str)
                        and b["text"]
                        and b.get("citations") in (None, [])
                        for b in completion.content
                    )
                    and "".join(b["text"] for b in completion.content).strip() == "NONE"
                ):
                    reasons.append("generated_none")
                    return response
                failure = checks.check_answer(completion.content, evidence)
                asked = gates.request(text, self.chunks, self.gate_vocab)
                if not failure and not checks.number_bound(
                    completion.content,
                    evidence,
                    asked.parts,
                    modifiers=asked.literal,
                    asked=asked,
                    vehicles=self.chunks,
                ):
                    failure.append("number_not_bound")
                if not failure:
                    claims = checks.answer_claims(completion.content, evidence)
                    questions = {
                        f"supported_{i}": {
                            "type": "noul",
                            "instructions": self.verify_prompt["supported"]
                            + f" Judge claims[{i}] only.",
                        }
                        for i in range(len(claims))
                    }
                    questions["responsive"] = {
                        "type": "noul",
                        "instructions": self.verify_prompt["responsive"],
                    }
                    verification = {
                        "model": jc.model,
                        "state": {"question": text, "claims": claims},
                        "questions": questions,
                    }
                    verified = pick_call(
                        jc,
                        verification,
                        "verify",
                        label="verify" if attempt == 0 else f"verify_{attempt + 1}",
                    )
                    nonresponsive = (
                        verified["responsive"]["noul"]
                        < self.settings.defaults["thresholds"]["responsive"]
                    )
                    if nonresponsive:
                        failure.append("not_responsive")
                    if any(
                        verified[f"supported_{i}"]["noul"]
                        < self.settings.defaults["thresholds"]["supported"]
                        for i in range(len(claims))
                    ):
                        failure.append("unsupported_claim")
                draft_checks.append(
                    {
                        "attempt": attempt + 1,
                        "text_blocks": len(completion.content),
                        "reasons": list(failure),
                    }
                )
                if not failure:
                    response.verdict = "RERUN_PASS" if attempt else "PASS"
                    response.answer = "".join(b["text"] for b in completion.content)
                    response.sources = [source]
                    response.warnings = warnings
                    for block in completion.content:
                        for c, _ in checks.citation_spans(block, evidence):
                            response.citations.append(
                                Citation.model_validate(
                                    {
                                        **{
                                            k: c.get(k)
                                            for k in (
                                                "type",
                                                "document_index",
                                                "document_title",
                                                "start_char_index",
                                                "end_char_index",
                                                "cited_text",
                                            )
                                        },
                                        "source_id": chunk["id"],
                                    }
                                )
                            )
                    return response
                reasons.extend(failure)
            if nonresponsive:
                return response
            quote([chunk], "FAIL")
            response.warnings = warnings
            return response
        except ConfigurationRequired:
            response.verdict = "ERROR"
            response.error = ErrorDetail(
                code="configuration_required",
                message="Selected exact provider profile or credentials require configuration.",
            )
            reasons.append("configuration_required")
            return response
        except Stopped as error:
            response.verdict = "ERROR"
            response.cancelled = error.cancelled
            response.error = ErrorDetail(
                code="cancelled" if error.cancelled else "internal_error",
                message=str(error),
            )
            reasons.append("cancelled" if error.cancelled else "deadline")
            return response
        except (
            jev.Invalid,
            jev.Temporary,
            jev.Fatal,
            jev.Rejected,
            claude.Failed,
        ) as error:
            response.verdict = "ERROR"
            response.error = ErrorDetail(
                code="internal_error",
                message="Required model reply failed validation or transport.",
            )
            if isinstance(error, claude.Failed) and error.completion is not None:
                usage("generate", cc, error.completion, generation_index)
            reasons.append("model_error")
            return response
        except Exception:  # noqa: BLE001 - fail closed and record sanitized unexpected failures
            response.verdict = "ERROR"
            response.answer = ""
            response.sources = []
            response.citations = []
            response.warnings = []
            response.candidates = []
            response.error = ErrorDetail(
                code="internal_error", message="Backend pipeline failed."
            )
            reasons.append("internal_error")
            return response
        finally:
            # The pointer is a hint read outside the lock, so a slow board never delays cancel
            # acknowledgement; it is attached below only if the request is still live.
            pointer = None
            if (
                self.board is not None
                and response.verdict == "NONE"
                and not response.candidates
                and "context_mismatch" not in reasons
                and not cancel.is_set()
            ):
                pointer = self._board_pointer(text, vehicle, job, reasons)
            # Shared with service cancellation: once this lock is held, final
            # result and the one metadata row commit before cancel can acknowledge.
            with self.finalization_lock:
                stopped = cancel.is_set() or time.monotonic() >= budget.deadline
                if response.verdict == "ERROR" or stopped:
                    response.severity = "high"  # fail closed on any error path
                    response.candidates = []
                    response.board = None
                if stopped:
                    response.verdict = "ERROR"
                    response.answer = ""
                    response.sources = []
                    response.citations = []
                    response.warnings = []
                    response.cancelled = cancel.is_set()
                    reason = "cancelled" if response.cancelled else "deadline"
                    response.error = ErrorDetail(
                        code="cancelled" if response.cancelled else "internal_error",
                        message="Operation cancelled."
                        if response.cancelled
                        else "Operation deadline exceeded.",
                    )
                    if reason not in reasons:
                        reasons.append(reason)
                if stopped:
                    pointer = None
                response.board = pointer
                response.timings_ms["total"] = (time.monotonic() - started) * 1000
                record(
                    self.paths.logs,
                    request_id,
                    {
                        "operation": "ask",
                        "verdict": response.verdict,
                        "reasons": reasons,
                        "draft_checks": draft_checks,
                        "selected_ids": selected,
                        "timings_ms": response.timings_ms,
                        "usage": [u.model_dump() for u in response.usage],
                        "jev_provider": self.settings.jev_provider,
                        "claude_provider": self.settings.claude_provider,
                        "config_hash": self.settings.config_hash,
                        "prompt_hash": self.prompt_hash,
                        "corpus_hash": self.corpus_hash,
                        "board_post_id": pointer.post_id if pointer else None,
                        "board_identical": pointer.identical if pointer else None,
                    },
                )
                response.debug = DebugInfo.from_costs(
                    costs=[
                        StageCost(stage=u.stage, cost_usd=u.cost_usd)
                        for u in response.usage
                    ],
                    probabilities=probabilities,
                    shortlist_size=shortlist_size,
                    pick=picked,
                    reasons=list(reasons),
                    timings_ms=dict(response.timings_ms),
                    prompt_hash=self.prompt_hash,
                    config_hash=self.settings.config_hash,
                    corpus_hash=self.corpus_hash,
                )
