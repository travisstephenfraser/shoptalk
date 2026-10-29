"""Protocol v1. Shared wire types only; no server or pipeline imports."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    StringConstraints,
    field_validator,
)

PROTOCOL_VERSION = 1
SETTING_NAMES = frozenset(
    {
        "JEV_PROVIDER",
        "CLAUDE_PROVIDER",
        "TYPESAFE_API_KEY",
        "ANTHROPIC_API_KEY",
        "OPENROUTER_API_KEY",
    }
)
NonNegative = Annotated[float, Field(ge=0, allow_inf_nan=False)]
Question = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)
]
SourceType = Literal["train", "task", "step", "hazard"]
ErrorCode = Literal[
    "invalid_input",
    "unauthorized",
    "busy",
    "configuration_required",
    "not_available",
    "cancelled",
    "internal_error",
]


class WireModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    @field_validator("protocol_version", mode="before", check_fields=False)
    @classmethod
    def exact_protocol(cls, value: object) -> int:
        if type(value) is not int or value != PROTOCOL_VERSION:
            raise ValueError("unsupported protocol version")
        return value


class Bootstrap(WireModel):
    protocol_version: Literal[1]
    token: SecretStr = Field(repr=False, exclude=True)
    overrides: dict[str, str] = Field(default_factory=dict, repr=False, exclude=True)

    @field_validator("token")
    @classmethod
    def strong_token(cls, value: SecretStr) -> SecretStr:
        token = value.get_secret_value()
        if len(token) != 64 or any(c not in "0123456789abcdef" for c in token):
            raise ValueError("token must be 64 lowercase hexadecimal characters")
        return value

    @field_validator("overrides")
    @classmethod
    def known_settings(cls, value: dict[str, str]) -> dict[str, str]:
        if value.keys() - SETTING_NAMES:
            raise ValueError("unknown session setting")
        return value


class ReadyEvent(WireModel):
    event: Literal["ready"] = "ready"
    protocol_version: Literal[1] = PROTOCOL_VERSION
    port: int = Field(strict=True, ge=1, le=65535)


class AskRequest(WireModel):
    request_id: UUID
    text: Question


class CancelRequest(WireModel):
    request_id: UUID


class CancelResponse(WireModel):
    request_id: UUID
    cancelled: bool


class ErrorDetail(WireModel):
    code: ErrorCode
    message: str


class ErrorResponse(WireModel):
    error: ErrorDetail


class Source(WireModel):
    chunk_id: str
    document: str
    section: str
    type: SourceType
    text: str
    synthetic: bool
    provenance: str | None = None


class Citation(WireModel):
    type: Literal["char_location"] = "char_location"
    source_id: str
    document_index: int = Field(ge=0)
    document_title: str | None = None
    start_char_index: int = Field(ge=0)
    end_char_index: int = Field(ge=0)
    cited_text: str


class UsageEntry(WireModel):
    stage: str
    provider: str
    requested_model: str
    served_model: str | None = None
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    cost_usd: NonNegative | None = None
    cost_estimated: bool = False


class AskResponse(WireModel):
    request_id: UUID
    heard: str
    type: Literal["train", "task", "step", "hazard", "other"] | None
    verdict: Literal["PASS", "RERUN_PASS", "QUOTED", "FAIL", "NONE", "ERROR"]
    answer: str
    warnings: list[str]
    sources: list[Source]
    citations: list[Citation]
    timings_ms: dict[str, NonNegative]
    usage: list[UsageEntry]
    cancelled: bool = False
    error: ErrorDetail | None = None


class TranscriptionResponse(WireModel):
    request_id: UUID
    heard: str
    timings_ms: dict[str, NonNegative]
    cancelled: bool = False


class ProviderStatus(WireModel):
    provider: Literal["typesafe", "anthropic", "openrouter"]
    configured: bool
    supported: bool


class ProvidersStatus(WireModel):
    jev: ProviderStatus
    claude: ProviderStatus


class VoiceStatus(WireModel):
    available: bool
    model_present: bool
    reason: Literal["not_implemented", "model_missing", "load_failed", "ready"]


class OperationsStatus(WireModel):
    ask: bool
    transcribe: bool


class HealthResponse(WireModel):
    protocol_version: Literal[1] = PROTOCOL_VERSION
    index_ready: bool
    providers: ProvidersStatus
    voice: VoiceStatus
    operations: OperationsStatus
