"""ShopTalk's localhost web mode: the built front end and the /api routes on one origin.

    python -m app.web --mode team|session --data-dir ABS --settings ABS --roster ABS --static ABS
                      [--model-path ABS] [--port 5057]

Beside Patrick's stdin sidecar (`python -m app`), which is unchanged. This mode binds 127.0.0.1
only and stops other local pages from using the API: before any routing, body read, HTML or asset,
the raw Host must be exactly 127.0.0.1:<port> or localhost:<port>; every /api call needs the launch
token (handed to the page in index.html, same origin), `X-ShopTalk: 1`, and a same-origin Origin
when one is sent. There are no CORS headers.

`--mode session` is for outside participants: Ask, board posts and board replies accept only lines
from the server-owned script (`prompts/session-catalog-v1.json`), checked before any provider call
or board write, and tips are refused. `--mode team` (the default) accepts the team's own free text.
A tip (`POST /api/board/tips`) is stored locally with no provider call of any kind.

Model payloads (Jev, Claude) are built from question and corpus text only: never roster data,
tokens, keys or board text.
"""

import argparse
import logging
import os
import re
import secrets
import stat
import sys
import threading
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Annotated
from uuid import uuid4

import uvicorn
from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import SecretStr
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from starlette.types import Scope

from app import catalog as catalog_module
from app import contacts as contacts_module
from app import db
from app import roster as roster_module
from app.board import DraftConflict, SqliteBoardStore, same_draft
from app.config import Settings, load_settings
from app.paths import DataPaths, resource_path
from app.pipeline import Pipeline
from app.schemas import (
    SETTING_NAMES,
    AskRequest,
    AskResponse,
    CancelRequest,
    CancelResponse,
    ErrorCode,
    HealthResponse,
)
from app.server import PrivateBoundary, Refusal, read_upload
from app.services import NoSpeechError, RealServices, ServiceError
from app.web_models import (
    ActivityEntry,
    ActivityResponse,
    Answer,
    AnswerRequest,
    Approval,
    ApproveRequest,
    ApproveResponse,
    Contact,
    ContactsResponse,
    DocDetail,
    DocHistoryResponse,
    DocsResponse,
    DocSummary,
    DocVersion,
    Employee,
    ModeResponse,
    Note,
    NoteRemoved,
    NoteRequest,
    Person,
    Post,
    PostRequest,
    PostsResponse,
    RejectResponse,
    RestoreRequest,
    RosterResponse,
    ScriptResponse,
    SearchResponse,
    SigninRequest,
    Status,
    Thread,
    TipRequest,
    VehiclesResponse,
    VocabularyResponse,
    VoteResponse,
    WebErrorResponse,
    WebTranscriptionResponse,
)

DEFAULT_PORT = 5057
UPLOAD_PATH = "/api/transcribe"
CSP = "default-src 'self'; frame-ancestors 'none'"
# Provider settings come only from the 0600 settings file; inherited ones are cleared.
PROVIDER_PREFIXES = ("ANTHROPIC_", "OPENROUTER_", "TYPESAFE_")
MODE_LABELS = {"team": "Team mode", "session": "Pilot session · scripted"}
NOT_IN_SCRIPT = "Say or choose a scripted line."
HEAD = re.compile(r"<head(?:\s[^>]*)?>", re.IGNORECASE)


class Refused(Exception):
    """A route's refusal in the error envelope; raised from helpers, answered by a handler."""

    def __init__(
        self, status: int, code: ErrorCode, message: str, detail: str | None = None
    ):
        super().__init__(message)
        self.status, self.code, self.message, self.detail = (
            status,
            code,
            message,
            detail,
        )


def web_error(
    status: int, code: ErrorCode, message: str, detail: str | None = None
) -> JSONResponse:
    body = WebErrorResponse(error={"code": code, "message": message, "detail": detail})
    return JSONResponse(
        body.model_dump(mode="json", exclude_none=True), status_code=status
    )


def web_policy(token: str, port: int, public_origin: str | None = None):
    """Host on every request; token, custom header and a same-origin Origin on /api.

    Localhost only, unless `public_origin` (an https origin) is given: then that origin's host is
    the only Host and that origin the only Origin. Only the hosted team demo passes it
    (deploy/vercel_demo.py); the launcher never does."""
    if public_origin is None:
        hosts = {f"127.0.0.1:{port}".encode(), f"localhost:{port}".encode()}
        origins = {f"http://127.0.0.1:{port}".encode(), f"http://localhost:{port}".encode()}
    else:
        match = re.fullmatch(r"https://([a-z0-9.-]+)", public_origin)
        if match is None:
            raise ValueError("public_origin must be an https origin with no path or port")
        hosts = {match.group(1).encode()}
        origins = {public_origin.encode()}
    authorization = f"Bearer {token}".encode("ascii")

    def check(scope: Scope) -> Refusal:
        def values(name):
            return [v for k, v in scope["headers"] if k.lower() == name]

        host = values(b"host")
        # Only the raw Host counts; X-Forwarded-Host and friends are never read.
        if len(host) != 1 or host[0] not in hosts:
            return 400, "invalid_input", "Unknown host."
        path = scope["path"]
        if path != "/api" and not path.startswith("/api/"):
            return None
        supplied = values(b"authorization")
        if len(supplied) != 1 or not secrets.compare_digest(supplied[0], authorization):
            return 401, "unauthorized", "Session authentication required."
        if values(b"x-shoptalk") != [b"1"]:
            return 401, "unauthorized", "Session authentication required."
        origin = values(b"origin")
        if len(origin) > 1 or (origin and origin[0] not in origins):
            return 403, "unauthorized", "Cross-origin requests are refused."
        return None

    return check


def inject_token(html: str, token: str) -> bytes:
    if "shoptalk-token" in html:
        raise ValueError("index.html already carries a token")
    if len(HEAD.findall(html)) != 1:
        raise ValueError("index.html needs exactly one <head>")
    meta = f'<meta name="shoptalk-token" content="{token}">'
    return HEAD.sub(lambda m: m.group(0) + meta, html, count=1).encode("utf-8")


def create_web_app(
    settings: Settings,
    services: RealServices,
    board: SqliteBoardStore,
    roster: list,
    catalog: catalog_module.Catalog,
    contacts: tuple[contacts_module.Contact, ...],
    mode: str,
    static_dir: Path,
    port: int,
    *,
    public_origin: str | None = None,
) -> FastAPI:
    token = settings.session_token.get_secret_value()
    if len(token) != 64 or any(c not in "0123456789abcdef" for c in token):
        raise ValueError("a valid session token is required")
    if mode not in MODE_LABELS:
        raise ValueError("mode is team or session")
    session = mode == "session"
    static_dir = Path(static_dir).resolve()
    index = inject_token((static_dir / "index.html").read_text(encoding="utf-8"), token)
    assets = (static_dir / "assets").resolve()
    people = {p.id: p for p in roster}
    vehicles = frozenset(services.vehicles())
    documents = {d["doc"]: d for d in services.documents()}

    app = FastAPI(
        debug=False,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        telemetry={
            "tracing": False,
            "metrics": False,
            "logs": False,
            "auto_configure": False,
        },
    )
    app.add_middleware(
        PrivateBoundary, policy=web_policy(token, port, public_origin), upload_path=UPLOAD_PATH
    )

    @app.exception_handler(Refused)
    async def refused(_request: Request, exc: Refused):
        return web_error(exc.status, exc.code, exc.message, exc.detail)

    @app.exception_handler(HTTPException)
    async def route_error(_request: Request, exc: HTTPException):
        return web_error(
            exc.status_code, "invalid_input", "Route or method does not exist."
        )

    @app.exception_handler(RequestValidationError)
    async def invalid_input(_request: Request, _exc: RequestValidationError):
        return web_error(
            422, "invalid_input", "Request does not match the web protocol."
        )

    async def call(function, *args, **kwargs):
        try:
            return await run_in_threadpool(function, *args, **kwargs)
        except ServiceError as error:
            raise Refused(error.status, error.code, str(error)) from None
        except Exception:  # noqa: BLE001 - nothing private crosses this boundary
            raise Refused(500, "internal_error", "Backend operation failed.") from None

    async def board_call(
        function, *args, invalid="The board refused this change.", **kwargs
    ):
        try:
            return await run_in_threadpool(function, *args, **kwargs)
        except PermissionError:
            raise Refused(403, "unauthorized", "Only a lead may do this.") from None
        except KeyError:
            raise Refused(
                404, "invalid_input", "No such post, answer or note."
            ) from None
        except DraftConflict:
            raise draft_conflict() from None
        except ValueError:
            raise Refused(422, "invalid_input", invalid) from None
        except Exception:  # noqa: BLE001
            raise Refused(500, "internal_error", "Backend operation failed.") from None

    def not_in_script():
        return Refused(422, "invalid_input", NOT_IN_SCRIPT, "not_in_script")

    def draft_conflict():
        return Refused(409, "invalid_input", "This draft key was used for another draft.")

    def employee(request: Request):
        """Role-play identity: exactly one X-Employee-Id naming a roster entry."""
        supplied = request.headers.getlist("x-employee-id")
        if len(supplied) != 1 or supplied[0] not in people:
            raise Refused(401, "unauthorized", "Sign in as a person on the roster.")
        return people[supplied[0]]

    def context(vehicle, system):
        if vehicle is not None and vehicle not in vehicles:
            raise Refused(
                422,
                "invalid_input",
                "Vehicle is not a vehicle in the shop's documents.",
            )
        if system is not None and system not in db.SYSTEMS:
            raise Refused(
                422, "invalid_input", "System is not one of the shop's systems."
            )

    def scope_system(vehicle, job, system):
        """Check a draft's vehicle, job and system; the system is the job document's when set."""
        context(vehicle, system)
        if job is None:
            return system
        if job not in documents:
            raise Refused(
                422,
                "invalid_input",
                "Job is not a document in the shop's documents.",
            )
        if system is not None and system != documents[job]["system"]:
            raise Refused(
                422, "invalid_input", "System does not match the job's document."
            )
        return documents[job]["system"]

    def who(ref) -> Person:
        person = people.get(ref["id"])
        return Person(
            id=ref["id"], name=ref["name"], role=person.role if person else None
        )

    def as_post(p) -> dict:
        return {
            **{k: p[k] for k in Post.model_fields if k != "author"},
            "author": who(p["author"]),
        }

    def as_note(n) -> Note:
        return Note(
            note_id=n["note_id"],
            post_id=n["post_id"],
            answer_id=n["answer_id"],
            target_doc=n["target_doc"],
            text=n["text"],
            author=who(n["author"]),
            approver=who(n["approver"]),
            publisher=who(n["publisher"]),
            published_at=n["published_at"],
            edited_by=who(n["edited_by"]) if n.get("edited_by") else None,
            simulated=True,
        )

    # --- page and built assets (Host-checked only) -------------------------------------
    page_headers = {
        "Cache-Control": "no-store",
        "Content-Security-Policy": CSP,
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer",
    }

    @app.get("/")
    async def page():
        return Response(
            index, media_type="text/html; charset=utf-8", headers=page_headers
        )

    @app.get("/assets/{name:path}")
    async def asset(name: str):
        parts = name.split("/")
        if not name or any(
            not p or p in (".", "..") or p.startswith(".") for p in parts
        ):
            raise Refused(404, "invalid_input", "Not found.")
        path = (assets / name).resolve()
        if not path.is_relative_to(assets) or not path.is_file():
            raise Refused(404, "invalid_input", "Not found.")
        return FileResponse(path, headers={"X-Content-Type-Options": "nosniff"})

    # --- reads ---------------------------------------------------------------------------
    @app.get("/api/health", response_model=HealthResponse)
    async def health():
        return await call(services.status)

    @app.get("/api/mode", response_model=ModeResponse)
    async def current_mode():
        return ModeResponse(mode=mode)

    @app.get("/api/script", response_model=ScriptResponse)
    async def script():
        if not session:
            raise Refused(404, "invalid_input", "Team mode has no script.")
        return ScriptResponse(**catalog.script())

    @app.get("/api/vehicles", response_model=VehiclesResponse)
    async def list_vehicles():
        return VehiclesResponse(vehicles=sorted(vehicles))

    @app.get("/api/contacts", response_model=ContactsResponse)
    async def list_contacts(vehicle: str | None = None, system: str | None = None):
        context(vehicle, system)
        rows = [
            c
            for c in contacts
            if (vehicle is None or c.vehicle in (vehicle, contacts_module.ALL_VEHICLES))
            and (system is None or system in c.systems)
        ]
        return ContactsResponse(
            contacts=[Contact(**{**asdict(c), "systems": list(c.systems)}) for c in rows],
            synthetic=True,
        )

    @app.get("/api/vocabulary", response_model=VocabularyResponse)
    async def vocabulary():
        return VocabularyResponse(parts=await call(services.vocabulary))

    @app.get("/api/docs", response_model=DocsResponse)
    async def list_docs(vehicle: str | None = None, system: str | None = None):
        context(vehicle, system)
        rows = await call(services.documents, vehicle=vehicle, system=system)
        return DocsResponse(documents=[DocSummary(**r) for r in rows])

    @app.get("/api/docs/{doc}", response_model=DocDetail)
    async def document(doc: str):
        if doc not in documents:
            raise Refused(404, "invalid_input", "No such document.")
        detail = await call(services.document, doc)
        notes = await board_call(board.notes_for, doc)
        return DocDetail(**detail, notes=[as_note(n) for n in notes])

    @app.get("/api/search", response_model=SearchResponse)
    async def search(
        q: Annotated[str, Query(min_length=1, max_length=500)],
        vehicle: str | None = None,
    ):
        context(vehicle, None)
        return SearchResponse(**await call(services.search, q, vehicle=vehicle))

    # --- ask and voice -------------------------------------------------------------------
    @app.post("/api/ask", response_model=AskResponse)
    async def ask(body: AskRequest):
        request_id = str(body.request_id)
        text = body.text
        if session:
            line = catalog.resolve(body.text)
            if line is None:
                # Only the outcome is logged; the text goes nowhere.
                await call(services.record_refusal, request_id, "ask", "not_in_script")
                raise not_in_script()
            # From here on only the approved line is used, never the input that matched it.
            text = line.text
        result = await call(
            services.ask,
            text,
            request_id=request_id,
            cancel=threading.Event(),
            vehicle=body.vehicle,
            job=body.job,
        )
        if (
            result.error is not None
            and result.error.code == "configuration_required"
            and not result.usage
        ):
            raise Refused(503, "configuration_required", result.error.message)
        return result

    @app.post(UPLOAD_PATH, response_model=WebTranscriptionResponse)
    async def transcribe(request: Request):
        upload = await read_upload(request)
        if isinstance(upload, JSONResponse):
            return upload
        request_id, wav = upload
        try:
            result = await run_in_threadpool(
                services.transcribe,
                wav,
                request_id=request_id,
                cancel=threading.Event(),
            )
        except NoSpeechError as error:
            return WebTranscriptionResponse(
                request_id=request_id,
                heard="",
                no_speech=True,
                timings_ms=error.timings_ms,
            )
        except ServiceError as error:
            raise Refused(error.status, error.code, str(error)) from None
        except Exception:  # noqa: BLE001
            raise Refused(500, "internal_error", "Backend operation failed.") from None
        heard = result.heard
        if session:
            line = catalog.resolve_any(result.heard)
            if line is None:
                # An off-script transcript is dropped here: it is never returned or logged.
                raise not_in_script()
            heard = line.text
        return WebTranscriptionResponse(
            request_id=request_id,
            heard=heard,
            no_speech=False,
            timings_ms=result.timings_ms,
        )

    @app.post("/api/cancel", response_model=CancelResponse)
    async def cancel(body: CancelRequest):
        cancelled = await call(services.cancel, str(body.request_id))
        return CancelResponse(request_id=body.request_id, cancelled=cancelled)

    # --- board (role-play identity) ------------------------------------------------------
    @app.get("/api/roster", response_model=RosterResponse)
    async def roster_list():
        return RosterResponse(
            roster=[
                Employee(id=p.id, name=p.name, role=p.role, bay=p.bay)
                for p in people.values()
            ]
        )

    @app.post("/api/signin", response_model=Employee)
    async def signin(body: SigninRequest):
        person = people.get(body.id)
        if person is None:
            raise Refused(401, "unauthorized", "That ID is not on the roster.")
        return Employee(
            id=person.id, name=person.name, role=person.role, bay=person.bay
        )

    @app.post("/api/board/posts", response_model=Post)
    async def create_post(body: PostRequest, request: Request):
        author = employee(request)
        question = body.question
        if session:
            line = catalog.resolve(body.question, kind="board_questions")
            if line is None:
                raise not_in_script()
            question = line.text
        system = scope_system(body.vehicle, body.job, body.system)
        # A replay is answered (or refused) before the paid severity call; the store rechecks the
        # same rule inside its write transaction for a replay that races this one.
        existing = await board_call(board.post_for_key, author.id, body.idempotency_key)
        if existing is not None:
            if not same_draft(
                existing, "question", question, body.vehicle, body.job, system
            ):
                raise draft_conflict()
            return as_post(existing)
        # Severity is the server's: one Jev call on the exact text, before the write transaction.
        severity, classified = await call(
            services.classify_severity, question, request_id=str(uuid4())
        )
        created = await board_call(
            board.create_post,
            author,
            question,
            severity,
            classified,
            body.vehicle,
            body.job,
            system,
            body.idempotency_key,
        )
        return as_post(created)

    @app.post("/api/board/tips", response_model=Post)
    async def create_tip(body: TipRequest, request: Request):
        # Session mode accepts only scripted lines, and a tip is never one: refused before anything
        # else. A tip makes no provider call and writes no request-log row (board text stays local).
        if session:
            raise not_in_script()
        author = employee(request)
        system = scope_system(body.vehicle, body.job, body.system)
        created = await board_call(
            board.create_tip,
            author,
            body.text,
            body.vehicle,
            body.job,
            system,
            body.idempotency_key,
        )
        return as_post(created)

    @app.get("/api/board/posts", response_model=PostsResponse)
    async def list_posts(
        status: Status | None = None,
        author_id: Annotated[str | None, Query(max_length=64)] = None,
        vehicle: str | None = None,
        system: str | None = None,
    ):
        context(vehicle, system)
        rows = await board_call(
            board.list_posts,
            status=status,
            author_id=author_id,
            vehicle=vehicle,
            system=system,
        )
        return PostsResponse(posts=[as_post(p) for p in rows])

    async def thread_of(post_id: int) -> Thread:
        p = await board_call(board.get_post, post_id)
        approval = p["approval"]
        return Thread(
            **as_post(p),
            answers=[
                Answer(
                    id=a["id"],
                    post_id=p["id"],
                    author=who(a["author"]),
                    text=a["text"],
                    votes=a["votes"],
                    approved=a["approved"],
                    created_at=a["created_at"],
                    edited_by=who(a["edited_by"]) if a.get("edited_by") else None,
                    edited_at=a.get("edited_at"),
                )
                for a in p["answers"]
            ],
            approval=Approval(
                answer_id=approval["answer_id"],
                lead=who(approval["lead"]),
                approved_at=approval["approved_at"],
            )
            if approval
            else None,
            notes=[as_note(n) for n in p["notes"]],
        )

    @app.get("/api/board/posts/{post_id}", response_model=Thread)
    async def thread(post_id: int):
        return await thread_of(post_id)

    @app.post("/api/board/posts/{post_id}/answers", response_model=Answer)
    async def add_answer(post_id: int, body: AnswerRequest, request: Request):
        author = employee(request)
        text = body.text
        if session:
            line = catalog.resolve(body.text, kind="board_replies")
            if line is None:
                raise not_in_script()
            text = line.text
        added = await board_call(board.add_answer, post_id, author, text)
        full = await thread_of(post_id)
        return next(a for a in full.answers if a.id == added["id"])

    @app.post("/api/board/answers/{answer_id}/vote", response_model=VoteResponse)
    async def vote(answer_id: int, request: Request):
        voter = employee(request)
        votes = await board_call(board.vote, answer_id, voter)
        return VoteResponse(answer_id=answer_id, votes=votes)

    @app.post("/api/board/answers/{answer_id}/approve", response_model=ApproveResponse)
    async def approve(
        answer_id: int, request: Request, body: ApproveRequest | None = None
    ):
        lead = employee(request)
        text = body.text if body else None
        if session and text is not None:
            # Session mode only takes approved script lines; a free-text edit is refused.
            raise not_in_script()
        done = await board_call(board.approve, answer_id, lead, text=text)
        return ApproveResponse(
            post_id=done["post_id"],
            answer_id=done["answer_id"],
            approver=who(done["approver"]),
            approved_at=done["approved_at"],
        )

    @app.post("/api/board/answers/{answer_id}/note", response_model=Note)
    async def add_note(answer_id: int, body: NoteRequest, request: Request):
        lead = employee(request)
        note = await board_call(
            board.add_note,
            answer_id,
            lead,
            body.target_doc,
            body.confirmed_scope.model_dump(),
            documents,
            invalid="The note's confirmed scope does not fit the target document.",
        )
        return as_note(note)

    @app.delete("/api/board/notes/{note_id}", response_model=NoteRemoved)
    async def remove_note(note_id: int, request: Request):
        lead = employee(request)
        await board_call(board.remove_note, note_id, lead)
        return NoteRemoved(note_id=note_id, removed=True)

    @app.post("/api/board/answers/{answer_id}/reject", response_model=RejectResponse)
    async def reject(answer_id: int, request: Request):
        lead = employee(request)
        done = await board_call(
            board.reject, answer_id, lead,
            invalid="This answer is approved, withdrawn or already rejected.",
        )
        return RejectResponse(**done)

    # --- activity and undo (each person sees and undoes only their own changes) ----------
    def as_entry(e) -> ActivityEntry:
        return ActivityEntry(**{k: e[k] for k in ActivityEntry.model_fields})

    @app.get("/api/activity", response_model=ActivityResponse)
    async def activity(request: Request):
        person = employee(request)
        entries = await board_call(board.activity, person.id)
        return ActivityResponse(entries=[as_entry(e) for e in entries])

    @app.post("/api/activity/{entry_id}/undo", response_model=ActivityEntry)
    async def undo(entry_id: int, request: Request):
        person = employee(request)
        done = await board_call(
            board.undo, entry_id, person, invalid="This change can no longer be undone."
        )
        return as_entry(done)

    # --- Docs note history -----------------------------------------------------------------
    def known_doc(doc):
        if doc not in documents:
            raise Refused(404, "invalid_input", "No such document.")

    def as_version(v) -> DocVersion:
        return DocVersion(
            id=v["id"],
            doc=v["doc"],
            created_at=v["created_at"],
            actor=who(v["actor"]),
            change=v["change"],
            restored_from=v["restored_from"],
            notes=[as_note(n) for n in v["notes"]],
        )

    @app.get("/api/docs/{doc}/history", response_model=DocHistoryResponse)
    async def doc_history(doc: str):
        known_doc(doc)
        versions = await board_call(board.doc_history, doc)
        return DocHistoryResponse(doc=doc, versions=[as_version(v) for v in versions])

    @app.post("/api/docs/{doc}/restore", response_model=DocVersion)
    async def restore(doc: str, body: RestoreRequest, request: Request):
        lead = employee(request)
        known_doc(doc)
        version = await board_call(
            board.restore, doc, body.version_id, lead,
            invalid="That version is already the current one.",
        )
        return as_version(version)

    return app


# --- launcher ----------------------------------------------------------------------------


class LaunchError(ValueError):
    """A refused launch; the message names the check and never a value."""


@dataclass(frozen=True)
class Built:
    app: FastAPI
    services: RealServices
    board: SqliteBoardStore
    settings: Settings
    catalog: catalog_module.Catalog
    mode: str
    port: int


def _port(value: str) -> int:
    try:
        port = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("port must be a number") from None
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("port must be from 1 to 65535")
    return port


def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m app.web", description="ShopTalk on localhost"
    )
    parser.add_argument("--mode", choices=tuple(MODE_LABELS), default="team")
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--settings", type=Path, required=True)
    parser.add_argument("--roster", type=Path, required=True)
    parser.add_argument("--static", type=Path, required=True)
    parser.add_argument("--model-path", type=Path)
    parser.add_argument("--port", type=_port, default=DEFAULT_PORT)
    return parser.parse_args(argv)


def clear_provider_env(environ) -> None:
    for name in list(environ):
        if name in SETTING_NAMES or name.startswith(PROVIDER_PREFIXES):
            del environ[name]


def check_paths(args: argparse.Namespace) -> None:
    named = {
        "data directory": args.data_dir,
        "settings": args.settings,
        "roster": args.roster,
        "static directory": args.static,
        "model path": args.model_path,
    }
    for label, path in named.items():
        if path is not None and (not path.is_absolute() or ".." in path.parts):
            raise LaunchError(f"the {label} path must be absolute, without '..'")
    static = args.static.resolve()
    if not static.is_dir() or not (static / "index.html").is_file():
        raise LaunchError("the static directory must hold a built index.html")
    for label, path in named.items():
        if label != "static directory" and path is not None:
            if path.resolve().is_relative_to(static):
                raise LaunchError(
                    f"the {label} must not be inside the static directory"
                )
    try:
        info = os.stat(args.settings)
    except OSError:
        raise LaunchError("the settings file is missing") from None
    if (
        not stat.S_ISREG(info.st_mode)
        or stat.S_IMODE(info.st_mode) != 0o600
        or info.st_uid != os.getuid()
    ):
        raise LaunchError("the settings file must be yours, a regular file, mode 0600")
    if not args.roster.is_file():
        raise LaunchError("the roster file is missing")


def launch(args: argparse.Namespace, environ) -> Built:
    """Validate, load and compose: one Pipeline with the board, injected into RealServices."""
    clear_provider_env(environ)
    check_paths(args)
    settings = load_settings(environ={}, dotenv_path=args.settings).model_copy(
        update={"session_token": SecretStr(secrets.token_hex(32))}
    )
    people = roster_module.load(args.roster)
    catalog = catalog_module.load()
    if args.mode == "session" and people != roster_module.load(
        resource_path(catalog.roster)
    ):
        raise LaunchError("session mode runs only with the script's fictional roster")
    paths = DataPaths.create(args.data_dir)
    board = SqliteBoardStore(
        paths.session_board if args.mode == "session" else paths.board
    )
    pipeline = Pipeline(settings, args.data_dir, board=board)
    services = RealServices(settings, args.data_dir, args.model_path, pipeline=pipeline)
    contacts = contacts_module.load(
        systems=set(db.SYSTEMS), vehicles=set(services.vehicles())
    )
    app = create_web_app(
        settings,
        services,
        board,
        people,
        catalog,
        contacts,
        args.mode,
        args.static,
        args.port,
    )
    return Built(app, services, board, settings, catalog, args.mode, args.port)


def main(argv=None) -> None:
    os.umask(0o077)
    logging.disable(logging.CRITICAL)
    args = parse_args(argv)
    try:
        built = launch(args, os.environ)
    except LaunchError as error:
        print(f"ShopTalk launch refused: {error}.", file=sys.stderr)
        raise SystemExit(2) from None
    except Exception:  # noqa: BLE001 - settings errors may sit next to secrets; say nothing more
        print(
            "ShopTalk launch failed; check the settings file, roster and data directory.",
            file=sys.stderr,
        )
        raise SystemExit(2) from None
    if built.mode == "session" and built.catalog.status != "approved":
        print(
            f"Session script status: {built.catalog.status}. Do not run sessions with "
            "participants until it is approved.",
            file=sys.stderr,
        )
    print(
        f"ShopTalk ({MODE_LABELS[built.mode]}) on http://127.0.0.1:{built.port}/",
        flush=True,
    )
    config = uvicorn.Config(
        built.app,
        host="127.0.0.1",
        port=built.port,
        access_log=False,
        log_config=None,
        log_level="critical",
        server_header=False,
        proxy_headers=False,
        ws="none",
        loop="asyncio",
        http="h11",
        timeout_graceful_shutdown=2,
    )
    try:
        uvicorn.Server(config).run()
    finally:
        built.services.close()


if __name__ == "__main__":
    main()
