"""Authenticated bounded loopback routes; pipeline and voice stay framework-independent."""

import secrets
import threading
from typing import Protocol
from uuid import UUID

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from python_multipart.exceptions import MultipartParseError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.exceptions import HTTPException
from starlette.formparsers import MultiPartException, MultiPartParser
from starlette.types import ASGIApp, Receive, Scope, Send

from app.config import Settings
from app.schemas import (
    AskRequest,
    AskResponse,
    CancelRequest,
    CancelResponse,
    ErrorCode,
    ErrorResponse,
    HealthResponse,
    TranscriptionResponse,
)
from app.services import ServiceError


class Services(Protocol):
    def ask(
        self,
        text: str,
        *,
        request_id: str,
        cancel: threading.Event,
        vehicle: str | None = None,
        job: str | None = None,
    ) -> AskResponse: ...
    def transcribe(
        self, wav: bytes, *, request_id: str, cancel: threading.Event
    ) -> TranscriptionResponse: ...
    def cancel(self, request_id: str) -> bool: ...
    def status(self) -> HealthResponse: ...


def error_response(status: int, code: ErrorCode, message: str) -> JSONResponse:
    body = ErrorResponse(error={"code": code, "message": message})
    return JSONResponse(body.model_dump(mode="json"), status_code=status)


class MemoryMultipartParser(MultiPartParser):
    # The entire envelope is already bounded by PrivateBoundary. Never roll raw
    # audio to disk through Starlette's smaller default spooling threshold.
    spool_max_size = 2097152 + 16384

    def close_files(self) -> None:
        # Pinned Starlette tracks every opened stream here, including incomplete
        # parts absent from returned FormData after a truncated multipart body.
        for stream in self._files_to_close_on_error:
            stream.close()


UPLOAD_LIMIT = 2097152 + 16384
BODY_LIMIT = 32768
# A refusal from an auth policy: (status, code, message), or None to let the request through.
Refusal = tuple[int, ErrorCode, str] | None


def bearer_policy(token: str):
    """The sidecar's policy: every path needs exactly one constant-time-checked bearer token."""
    authorization = f"Bearer {token}".encode("ascii")

    def check(scope: Scope) -> Refusal:
        supplied = [v for k, v in scope["headers"] if k.lower() == b"authorization"]
        if len(supplied) != 1 or not secrets.compare_digest(supplied[0], authorization):
            return 401, "unauthorized", "Session authentication required."
        return None

    return check


class PrivateBoundary:
    """Authenticate before parsing; bound streamed bodies as well as declared lengths.

    `policy` decides from the raw scope alone, before any body is read; the sidecar's default is
    `bearer_policy(token)`. `upload_path` is the one path allowed the audio-sized body.
    """

    def __init__(
        self,
        app: ASGIApp,
        token: str | None = None,
        *,
        policy=None,
        upload_path: str = "/transcribe",
    ):
        if policy is None:
            if token is None:
                raise ValueError("a token or an auth policy is required")
            policy = bearer_policy(token)
        self.app = app
        self.policy = policy
        self.upload_path = upload_path

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = scope["headers"]
        refusal = self.policy(scope)
        if refusal is not None:
            await error_response(*refusal)(scope, receive, send)
            return
        limit = UPLOAD_LIMIT if scope["path"] == self.upload_path else BODY_LIMIT
        lengths = [v for k, v in headers if k.lower() == b"content-length"]
        try:
            if len(lengths) > 1 or (
                lengths and (int(lengths[0]) < 0 or int(lengths[0]) > limit)
            ):
                raise ValueError
        except ValueError:
            await error_response(
                413, "invalid_input", "Request body exceeds the allowed size."
            )(scope, receive, send)
            return
        # Buffer only the small bounded protocol body before framework parsing.
        # Otherwise FastAPI can turn a receive-limit exception into a generic 400.
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > limit:
                await error_response(
                    413, "invalid_input", "Request body exceeds the allowed size."
                )(scope, receive, send)
                return
            body.extend(chunk)
            if not message.get("more_body", False):
                break
        delivered = False

        async def bounded_receive():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        await self.app(scope, bounded_receive, send)


async def read_upload(request: Request) -> tuple[str, bytes] | JSONResponse:
    """Exactly one request_id field and one WAV file part, parsed in memory, or the error."""
    parser = MemoryMultipartParser(
        request.headers,
        request.stream(),
        max_files=1,
        max_fields=1,
        max_part_size=4096,
    )
    try:
        try:
            form = await parser.parse()
        except (MultiPartException, MultipartParseError, ValueError):
            return error_response(
                422, "invalid_input", "Expected request_id and one WAV file."
            )
        try:
            if len(form.multi_items()) != 2 or set(form) != {"request_id", "file"}:
                raise ValueError
            request_id = UUID(str(form["request_id"]))
            file = form["file"]
            if not isinstance(file, UploadFile):
                raise TypeError
        except (ValueError, TypeError):
            return error_response(
                422, "invalid_input", "Expected request_id and one WAV file."
            )
        wav = await file.read(2097153)
        if len(wav) > 2097152:
            return error_response(413, "invalid_input", "WAV exceeds the allowed size.")
        return str(request_id), wav
    finally:
        parser.close_files()


def create_app(settings: Settings, services: Services) -> FastAPI:
    token = settings.session_token.get_secret_value()
    if len(token) != 64 or any(c not in "0123456789abcdef" for c in token):
        raise ValueError("a valid session token is required")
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
    app.add_middleware(PrivateBoundary, token=token)

    @app.exception_handler(HTTPException)
    async def route_error(_request: Request, exc: HTTPException):
        return error_response(
            exc.status_code,
            "invalid_input",
            "Route or method does not match protocol v2.",
        )

    @app.exception_handler(RequestValidationError)
    async def invalid_input(_request: Request, _exc: RequestValidationError):
        return error_response(
            422, "invalid_input", "Request does not match protocol v2."
        )

    async def invoke(function, *args, **kwargs):
        try:
            return await run_in_threadpool(function, *args, **kwargs)
        except ServiceError as error:
            return error_response(error.status, error.code, str(error))
        except Exception:  # noqa: BLE001 - private service boundary must sanitize all failures
            # No exception text, request text, secrets, or tracebacks cross this boundary.
            return error_response(500, "internal_error", "Backend operation failed.")

    @app.get("/healthz", response_model=HealthResponse)
    async def health():
        return await invoke(services.status)

    @app.post("/ask", response_model=AskResponse)
    async def ask(body: AskRequest):
        result = await invoke(
            services.ask,
            body.text,
            request_id=str(body.request_id),
            cancel=threading.Event(),
            vehicle=body.vehicle,
            job=body.job,
        )
        if (
            isinstance(result, AskResponse)
            and result.error is not None
            and result.error.code == "configuration_required"
            and not result.usage
        ):
            return error_response(503, "configuration_required", result.error.message)
        return result

    @app.post("/transcribe", response_model=TranscriptionResponse)
    async def transcribe(request: Request):
        upload = await read_upload(request)
        if isinstance(upload, JSONResponse):
            return upload
        request_id, wav = upload
        return await invoke(
            services.transcribe, wav, request_id=request_id, cancel=threading.Event()
        )

    @app.post("/cancel", response_model=CancelResponse)
    async def cancel(body: CancelRequest):
        result = await invoke(services.cancel, str(body.request_id))
        if isinstance(result, JSONResponse):
            return result
        return CancelResponse(request_id=body.request_id, cancelled=result)

    return app
