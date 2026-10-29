"""Concrete direct/OpenRouter Messages transports, preserving native citations."""

import http.client
import json
import urllib.error
import urllib.request
from dataclasses import dataclass

from app.http_transport import open_request
from app.jev import finite_cost, passage_text, scrub

URL = "https://api.anthropic.com/v1/messages"
VERSION = "2023-06-01"
MODEL = "claude-haiku-5-5"


class Failed(Exception):
    """Invalid exact model, transport, refusal, malformed or truncated response."""

    def __init__(self, message, *, completion=None):
        super().__init__(message)
        self.completion = completion


@dataclass(frozen=True)
class Completion:
    content: list[dict]
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost_usd: float | None = None


def document(chunk):
    return {
        "type": "document",
        "source": {
            "type": "text",
            "media_type": "text/plain",
            "data": passage_text(chunk),
        },
        "title": chunk["id"],
        "citations": {"enabled": True},
    }


def whole_corpus_body(question, chunks, system, *, max_tokens=1024):
    return {
        "model": MODEL,
        "max_tokens": max_tokens,
        "thinking": {"type": "disabled"},
        "system": system,
        "messages": [
            {
                "role": "user",
                "content": [
                    *[document(c) for c in chunks],
                    {"type": "text", "text": question},
                ],
            }
        ],
    }


class Client:
    def __init__(
        self,
        api_key,
        *,
        url=URL,
        timeout=8,
        provider="anthropic",
        model=MODEL,
        expected_model=None,
    ):
        if not api_key:
            raise ValueError("no selected Claude provider key")
        self._key, self.url, self.timeout = api_key, url, timeout
        self.provider, self.model = provider, model
        self.expected_model = expected_model or model

    def __repr__(self):
        return f"claude.Client(provider={self.provider!r}, timeout={self.timeout})"

    def _scrub(self, text):
        return scrub(text, self._key)

    def messages(self, body):
        return self.complete(body).content

    def complete(self, body, *, budget=None):
        if budget is None:
            return self._once(body, self.timeout)
        timeout = budget.remaining(self.timeout)
        return budget.call(lambda: self._once(body, timeout), timeout)

    def _once(self, body, timeout):
        body = {**body, "model": self.model}
        headers = {"anthropic-version": VERSION, "content-type": "application/json"}
        if self.provider == "openrouter":
            headers["Authorization"] = f"Bearer {self._key}"
            # No provider substitution that could drop native document citations.
            body["provider"] = {
                "only": ["Anthropic"],
                "allow_fallbacks": False,
                "require_parameters": True,
            }
        else:
            headers["x-api-key"] = self._key
        request = urllib.request.Request(
            self.url,
            data=json.dumps(body, ensure_ascii=False).encode(),
            headers=headers,
        )
        try:
            with open_request(request, timeout=timeout) as response:
                raw = response.read(1048577)
                if len(raw) > 1048576:
                    raise Failed("response exceeds limit")
                answer = json.loads(raw)
        except urllib.error.HTTPError as error:
            with error:
                error.read(1024)
            raise Failed(f"Provider HTTP {error.code}.") from None
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
            raise Failed("No usable provider reply.") from None
        if not isinstance(answer, dict) or not isinstance(answer.get("content"), list):
            raise Failed("Reply holds no content.")
        usage = answer.get("usage") if isinstance(answer.get("usage"), dict) else {}

        def tokens(name):
            value = usage.get(name)
            return value if type(value) is int and value >= 0 else None

        completion = Completion(
            answer["content"],
            answer.get("model"),
            tokens("input_tokens"),
            tokens("output_tokens"),
            finite_cost(usage.get("cost")),
        )
        if answer.get("model") != self.expected_model:
            raise Failed(
                "Reply model does not match exact configured identity.",
                completion=completion,
            )
        if answer.get("stop_reason") != "end_turn" or any(
            not isinstance(b, dict) or b.get("type") != "text"
            for b in answer["content"]
        ):
            raise Failed(
                "Answer refused, incomplete, or unsupported content.",
                completion=completion,
            )
        return completion
