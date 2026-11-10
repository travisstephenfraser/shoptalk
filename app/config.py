"""Explicit session configuration; no cwd search, provider fallback, or secret repr."""

import hashlib
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr

from app.paths import resource_path
from app.schemas import SETTING_NAMES


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    jev_provider: Literal["typesafe", "openrouter"] = "typesafe"
    claude_provider: Literal["anthropic", "openrouter"] = "anthropic"
    typesafe_api_key: SecretStr = Field(default=SecretStr(""), repr=False, exclude=True)
    anthropic_api_key: SecretStr = Field(
        default=SecretStr(""), repr=False, exclude=True
    )
    openrouter_api_key: SecretStr = Field(
        default=SecretStr(""), repr=False, exclude=True
    )
    session_token: SecretStr = Field(default=SecretStr(""), repr=False, exclude=True)
    defaults: dict[str, Any]
    config_hash: str


class ConfigurationRequired(Exception):
    """Selected credentials/profile missing; safe to expose without values."""


def provider_profile(settings: Settings, stage: str) -> dict[str, Any]:
    provider = settings.jev_provider if stage == "jev" else settings.claude_provider
    profile = settings.defaults["profiles"][stage][provider]
    if not profile["supported"]:
        raise ConfigurationRequired("Selected exact model profile is unsupported.")
    return profile


def _selected_key(settings: Settings, provider: str) -> str:
    value = {
        "typesafe": settings.typesafe_api_key,
        "anthropic": settings.anthropic_api_key,
        "openrouter": settings.openrouter_api_key,
    }[provider].get_secret_value()
    if not value.strip():
        raise ConfigurationRequired("Selected provider credential is missing.")
    return value


def make_jev_client(settings: Settings):
    from app import jev

    profile = provider_profile(settings, "jev")
    return jev.Client(
        _selected_key(settings, settings.jev_provider),
        provider=settings.jev_provider,
        timeout=settings.defaults["budgets_seconds"]["jev_attempt"],
        model=profile["requested_model"],
        expected_model=profile["expected_model"],
        url=profile["url"],
    )


def make_claude_client(settings: Settings):
    from app import claude

    profile = provider_profile(settings, "claude")
    return claude.Client(
        _selected_key(settings, settings.claude_provider),
        provider=settings.claude_provider,
        timeout=settings.defaults["budgets_seconds"]["claude"],
        model=profile["requested_model"],
        expected_model=profile["expected_model"],
        url=profile["url"],
    )


def make_clients(settings: Settings):
    return make_jev_client(settings), make_claude_client(settings)


def _explicit_dotenv(path: Path | None) -> dict[str, str]:
    if path is None:
        return {}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        raise ValueError("Cannot read explicit dotenv file.") from None
    values = {}
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, sep, value = line.partition("=")
        if not sep:
            raise ValueError("invalid explicit dotenv file")
        name, value = name.strip(), value.strip()
        if name in SETTING_NAMES:
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            values[name] = value
    return values


def load_settings(
    *,
    environ: Mapping[str, str],
    dotenv_path: Path | None = None,
    overrides: Mapping[str, str] | None = None,
    config_name: str = "config-v2.json",
) -> Settings:
    if overrides and overrides.keys() - SETTING_NAMES:
        raise ValueError("unknown session setting")
    values = _explicit_dotenv(dotenv_path)
    values.update({k: v for k, v in environ.items() if k in SETTING_NAMES})
    if overrides:
        values.update(overrides)
    jev = values.get("JEV_PROVIDER", "typesafe")
    claude = values.get("CLAUDE_PROVIDER", "anthropic")
    if jev not in ("typesafe", "openrouter") or claude not in (
        "anthropic",
        "openrouter",
    ):
        # Never embed rejected input (which might be a pasted key) in errors.
        raise ValueError("unsupported provider selection")
    config_bytes = resource_path("prompts/" + config_name).read_bytes()
    return Settings(
        jev_provider=jev,
        claude_provider=claude,
        typesafe_api_key=SecretStr(values.get("TYPESAFE_API_KEY", "")),
        anthropic_api_key=SecretStr(values.get("ANTHROPIC_API_KEY", "")),
        openrouter_api_key=SecretStr(values.get("OPENROUTER_API_KEY", "")),
        defaults=json.loads(config_bytes),
        config_hash=hashlib.sha256(config_bytes).hexdigest(),
    )
