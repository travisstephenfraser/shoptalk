"""Strict request and response models for the localhost web routes (`app.web`).

Every response model has fixture JSON in `tests/fixtures/web/<name>.json`, listed in RESPONSES; the
front end's `types.ts` mirrors these. Errors use the protocol's envelope, plus an optional
`detail` that names a web-only refusal (`not_in_script`).
"""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, StringConstraints

from app.schemas import (
    AskResponse,
    CancelResponse,
    ErrorCode,
    HealthResponse,
    NonNegative,
    Question,
    Severity,
    SourceType,
    WireModel,
)

Mode = Literal["team", "session"]
Role = Literal["technician", "lead"]
Status = Literal["open", "answered", "approved"]
Kind = Literal["question", "tip"]
Key = Annotated[
    str, StringConstraints(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")
]
Reply = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)
]
Name = Annotated[str, StringConstraints(min_length=1, max_length=200)]


# --- requests --------------------------------------------------------------------------


class SigninRequest(WireModel):
    id: Annotated[str, StringConstraints(min_length=1, max_length=64)]


class PostRequest(WireModel):
    """No severity field: severity is set by the server at post time."""

    question: Question
    vehicle: Name | None = None
    job: Name | None = None
    system: Name | None = None
    idempotency_key: Key


class TipRequest(WireModel):
    """A worker's own knowledge for the board. No severity: a tip is stored high, unclassified."""

    text: Reply
    vehicle: Name | None = None
    job: Name | None = None
    system: Name | None = None
    idempotency_key: Key


class AnswerRequest(WireModel):
    text: Reply


class Scope(WireModel):
    vehicle: Name
    system: Name
    job: Name | None = None


class NoteRequest(WireModel):
    target_doc: Name
    confirmed_scope: Scope


class ApproveRequest(WireModel):
    """Optional: a lead may edit the answer's text as they approve it (team mode only)."""

    text: Reply | None = None


class RestoreRequest(WireModel):
    version_id: int = Field(ge=1)


# --- responses -------------------------------------------------------------------------


class WebErrorDetail(WireModel):
    code: ErrorCode
    message: str
    detail: Literal["not_in_script"] | None = None


class WebErrorResponse(WireModel):
    error: WebErrorDetail


class ModeResponse(WireModel):
    mode: Mode


class VehiclesResponse(WireModel):
    vehicles: list[str]


class Contact(WireModel):
    id: str
    name: str
    kind: str
    phone: str
    hours: str
    systems: list[str]
    vehicle: str
    owner: str
    note: str


class ContactsResponse(WireModel):
    contacts: list[Contact]
    synthetic: Literal[True]


class VocabularyResponse(WireModel):
    parts: list[str]


class ScriptLine(WireModel):
    id: str
    text: str
    # Approved re-say forms of `text`; the device maps any of them to this line and sends `text`.
    variants: list[str]


class ScriptResponse(WireModel):
    questions: list[ScriptLine]
    board_questions: list[ScriptLine]
    board_replies: list[ScriptLine]


class WebTranscriptionResponse(WireModel):
    request_id: UUID
    heard: str
    no_speech: bool
    timings_ms: dict[str, NonNegative]


class DocSummary(WireModel):
    doc: str
    title: str
    vehicle: str
    system: str
    synthetic: bool
    steps: int = Field(ge=0)
    hazards: int = Field(ge=0)


class DocsResponse(WireModel):
    documents: list[DocSummary]


class DocSection(WireModel):
    chunk_id: str
    type: SourceType
    section: str
    body: str


class Person(WireModel):
    id: str
    name: str
    role: Role | None  # None when the id is no longer on the roster


class Note(WireModel):
    """A board answer appended to a document in Docs only, with who wrote, approved and added it."""

    note_id: int
    post_id: int
    answer_id: int
    target_doc: str
    text: str
    author: Person
    approver: Person
    publisher: Person
    published_at: str
    # The lead who changed the answer's text as they approved it; null when it is as written.
    edited_by: Person | None = None
    simulated: Literal[True]


class DocDetail(WireModel):
    doc: str
    title: str
    vehicle: str
    system: str
    synthetic: bool
    sections: list[DocSection]
    notes: list[Note]


class SearchHit(WireModel):
    chunk_id: str
    doc: str
    section: str
    snippet: str
    synthetic: bool


class CrewWord(WireModel):
    term: str
    means: list[str]


class SearchResponse(WireModel):
    results: list[SearchHit]
    related: list[SearchHit] = Field(max_length=5)
    nothing_matched: bool
    searched_for: list[CrewWord] = []


class Employee(WireModel):
    id: str
    name: str
    role: Role
    bay: str


class RosterResponse(WireModel):
    """The fictional roster: role-play sign-in lists these people."""

    roster: list[Employee]


class Post(WireModel):
    id: int
    kind: Kind
    author: Person
    question: str
    severity: Severity
    severity_classified: bool
    vehicle: str | None
    job: str | None
    system: str | None
    created_at: str
    answer_count: int = Field(ge=0)
    latest_answer_at: str | None
    # The newest answer not written by the post's author, or None (a tip's own answer is not one).
    latest_reply_at: str | None
    approved: bool
    status: Status


class PostsResponse(WireModel):
    posts: list[Post]


class Answer(WireModel):
    id: int
    post_id: int
    author: Person
    text: str
    votes: int = Field(ge=0)
    approved: bool
    created_at: str
    # The lead who changed this text as they approved it, and when; null when it is as written.
    edited_by: Person | None = None
    edited_at: str | None = None


class Approval(WireModel):
    answer_id: int
    lead: Person
    approved_at: str


class Thread(Post):
    """A post with its answers (the approved one first, then by Helpful votes) and its notes."""

    answers: list[Answer]
    approval: Approval | None
    notes: list[Note]


class VoteResponse(WireModel):
    answer_id: int
    votes: int = Field(ge=0)


class ApproveResponse(WireModel):
    post_id: int
    answer_id: int
    approver: Person
    approved_at: str


class NoteRemoved(WireModel):
    note_id: int
    removed: Literal[True]


class RejectResponse(WireModel):
    post_id: int
    answer_id: int
    rejected_at: str


ActivityKind = Literal[
    "question", "tip", "answer", "approve", "reject", "note_added", "note_removed", "restore",
    "undo",
]
Blocked = Literal["undone", "undo", "answered", "approved", "rejected", "changed"]


class ActivityEntry(WireModel):
    """One change a person made, and whether they can still undo it (and if not, why)."""

    id: int
    kind: ActivityKind
    created_at: str
    post_id: int | None
    answer_id: int | None
    note_id: int | None
    doc: str | None
    question: str | None
    # The post's status now, or None when there is no post or it was withdrawn.
    status: Status | None
    text: str | None
    edited: bool
    undone: bool
    undo_of: int | None
    undoable: bool
    blocked: Blocked | None


class ActivityResponse(WireModel):
    entries: list[ActivityEntry]


class DocVersion(WireModel):
    """A document's whole note list as it stood after one change."""

    id: int
    doc: str
    created_at: str
    actor: Person
    change: Literal["note_added", "note_removed", "restored"]
    restored_from: int | None
    notes: list[Note]


class DocHistoryResponse(WireModel):
    doc: str
    versions: list[DocVersion]


# Fixture name -> the model its JSON validates against. Several fixtures may share a model.
RESPONSES: dict[str, type[WireModel]] = {
    "health": HealthResponse,
    "mode": ModeResponse,
    "vehicles": VehiclesResponse,
    "contacts": ContactsResponse,
    "vocabulary": VocabularyResponse,
    "script": ScriptResponse,
    "ask-pass": AskResponse,
    "ask-candidates": AskResponse,
    "ask-none-board": AskResponse,
    "transcribe": WebTranscriptionResponse,
    "transcribe-no-speech": WebTranscriptionResponse,
    "cancel": CancelResponse,
    "docs": DocsResponse,
    "doc": DocDetail,
    "search": SearchResponse,
    "signin": Employee,
    "roster": RosterResponse,
    "post": Post,
    "tip": Post,
    "posts": PostsResponse,
    "thread": Thread,
    "answer": Answer,
    "vote": VoteResponse,
    "approve": ApproveResponse,
    "note": Note,
    "note-removed": NoteRemoved,
    "reject": RejectResponse,
    "activity": ActivityResponse,
    "undo": ActivityEntry,
    "doc-history": DocHistoryResponse,
    "restore": DocVersion,
    "error": WebErrorResponse,
    "error-not-in-script": WebErrorResponse,
}
