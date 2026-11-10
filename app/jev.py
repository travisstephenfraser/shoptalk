"""Jev (TypeSafe): one request that classifies a question and picks the passage that answers it.

Jev returns choices and probabilities, never text. Code builds the request, checks the reply
before anything reads it, and maps the chosen tag back to a chunk.

The client, its errors, the key scrubbing and the option shuffle come from
pepeclass/assign5-multiagent/pipeline/jev.py (MIT, same author).
"""

import hashlib
import http.client
import json
import math
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, replace

from app.http_transport import open_request
from app.operations import CeilingExceeded, Stopped

MODEL = "jev-1.13.0"  # pinned; jev-latest is an alias that moves
URL = "https://api.typesafe.ai/v1/systemone"
SHAPES = ("options", "state")
SEVERITIES = ("high", "medium", "low")
BEARER = re.compile(r"Bearer\s+[A-Za-z0-9._~+/=-]+", re.IGNORECASE)


class _ClientError(Exception):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.attempts = 1
        self.status = status  # the HTTP status, or None when no response came back


class Temporary(_ClientError):
    """429, 5xx, a timeout or network trouble. Tried once more, then raised."""


class Fatal(_ClientError):
    """401, 402, 403: the key or the account is the problem."""


class Rejected(_ClientError):
    """Any other 4xx: the server refused this request as sent."""


class Invalid(Exception):
    """A reply that cannot be trusted as an answer to the request. Nothing downstream may read it."""

    attempts = 1


@dataclass(frozen=True)
class Reply:
    answers: object
    model: object
    input_tokens: int | None
    output_tokens: int | None
    cost_usd: float | None = None
    prior_attempts: int = 0


def _digest(*parts):
    return hashlib.sha256(":".join(parts).encode()).hexdigest()


def _shuffled(options, text, salt):
    """A repeatable option order derived from the question, so no option is always first."""
    return dict(sorted(options.items(), key=lambda kv: _digest(salt, text, kv[0])))


def passage_text(chunk):
    return f"{chunk.get('vehicle', '')} | {chunk['title']} | {chunk['section']}\n{chunk['body']}"


def severity_question(prompt, question, *, salt="", order=None):
    """The one severity choice question. `order` overrides the hashed deal (tests, evidence runs)."""
    criteria = prompt["severity"]["criteria"]
    if order is None:
        criteria = _shuffled(criteria, question, f"severity{salt}")
    else:
        if sorted(order) != sorted(criteria):
            raise ValueError("order must name exactly the severity options")
        criteria = {k: criteria[k] for k in order}
    return {
        "type": "choice",
        "instructions": prompt["severity"]["instructions"],
        "criteria": criteria,
    }


def build_severity(question, prompt, *, model=MODEL, order=None):
    """A request that asks only the severity question."""
    return {
        "state": question,
        "model": model,
        "questions": {"severity": severity_question(prompt, question, order=order)},
    }


def severity_of(answers):
    """The validated severity choice; anything missing or unrecognised reads as high."""
    try:
        choice = answers["severity"]["choice"]
    except (KeyError, TypeError):
        return "high"
    return choice if isinstance(choice, str) and choice in SEVERITIES else "high"


def build_ask(question, chunks, prompt, *, shape, salt="", model=MODEL):
    """The request for one question over its shortlist, and the map from option tag to chunk id.

    `options`: the question is the state and each passage is the text of an option.
    `state`: the passages sit in the state beside the question and the options are bare tags, so
    the yes/no `answerable` question can see them too. Each question is answered against the state
    alone, which is why `answerable` exists only in this shape.
    """
    if shape not in SHAPES:
        raise ValueError(f"shape is one of {', '.join(SHAPES)}, not {shape!r}")
    # Tags are dealt in a hashed order, so a tag says nothing about where the search ranked its chunk.
    dealt = sorted(chunks, key=lambda c: _digest("tag", salt, question, c["id"]))
    tagged = {
        f"p_{chr(97 + i // 26)}{chr(97 + i % 26)}": c for i, c in enumerate(dealt)
    }
    texts = {tag: passage_text(c) for tag, c in tagged.items()}
    none = {"none": prompt["passage"]["none"]}
    questions = {
        "type": {
            "type": "choice",
            "instructions": prompt["type"]["instructions"],
            "criteria": _shuffled(prompt["type"]["criteria"], question, f"type{salt}"),
        }
    }
    if shape == "options":
        state, criteria = question, {**texts, **none}
    else:
        state, criteria = (
            {"question": question, "passages": texts},
            {**dict.fromkeys(tagged), **none},
        )
    questions["passage"] = {
        "type": "choice",
        "instructions": prompt["passage"]["instructions"],
        "criteria": _shuffled(criteria, question, f"passage{salt}"),
    }
    if shape == "state":
        questions["answerable"] = {
            "type": "noul",
            "instructions": prompt["answerable"]["instructions"],
        }
    if "severity" in prompt:
        questions["severity"] = severity_question(prompt, question, salt=salt)
    return {"state": state, "model": model, "questions": questions}, {
        tag: c["id"] for tag, c in tagged.items()
    }


def _probability(value):
    return type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 1


def validate(request, answers, model, *, expected_model=None):
    """Raise Invalid unless `answers` is a complete, well-formed reply to `request` from the pinned model."""
    if model != (expected_model if expected_model is not None else request["model"]):
        raise Invalid("the reply model does not match the exact configured identity")
    if not isinstance(answers, dict) or not answers:
        raise Invalid("the reply holds no answers")
    if set(answers) != set(request["questions"]):
        raise Invalid("the reply questions do not match the request")
    for name, question in request["questions"].items():
        answer = answers.get(name)
        if not isinstance(answer, dict):
            raise Invalid(f"{name}: no answer")
        if question["type"] == "choice":
            options, probabilities = (
                set(question["criteria"]),
                answer.get("probabilities"),
            )
            choice = answer.get("choice")
            if not isinstance(choice, str) or choice not in options:
                raise Invalid(f"{name}: the choice is not one of the options")
            if not isinstance(probabilities, dict) or set(probabilities) != options:
                raise Invalid(
                    f"{name}: the probabilities do not cover exactly the options"
                )
            if not all(_probability(p) for p in probabilities.values()):
                raise Invalid(f"{name}: a probability is not a number from 0 to 1")
            if abs(sum(probabilities.values()) - 1) > 0.01:
                raise Invalid(f"{name}: probabilities do not sum to one")
            if probabilities[choice] < max(probabilities.values()):
                raise Invalid(f"{name}: chosen option is not maximal")
        elif not _probability(answer.get("noul")):
            raise Invalid(f"{name}: the yes/no answer is not a number from 0 to 1")


def finite_cost(value):
    return (
        value
        if type(value) in (int, float) and math.isfinite(value) and value >= 0
        else None
    )


def scrub(text, api_key):
    """Error text as it may be shown or saved: the key and any bearer token taken out."""
    if api_key:
        text = text.replace(api_key, "[removed]")
    return BEARER.sub("Bearer [removed]", text)


class Client:
    """One HTTPS request per question to TypeSafe, tried a second time after a temporary failure."""

    def __init__(
        self,
        api_key,
        *,
        url=URL,
        timeout=3,
        provider="typesafe",
        model=MODEL,
        expected_model=None,
    ):
        if not api_key:
            raise ValueError("no TypeSafe key: set TYPESAFE_API_KEY")
        self._key, self.url, self.timeout = api_key, url, timeout
        self.provider, self.model = provider, model
        self.expected_model = expected_model or model

    def __repr__(self):
        return f"jev.Client(provider={self.provider!r}, timeout={self.timeout})"

    def call(self, request, *, budget=None):
        attempts = 0

        def once(timeout=None):
            nonlocal attempts
            attempts += 1
            return self._once(request, timeout=timeout)

        try:
            for attempt in range(2):
                if budget is not None:
                    budget.check()
                try:
                    if budget is None:
                        reply = once()
                    else:
                        timeout = budget.remaining(self.timeout)
                        try:
                            reply = budget.call(
                                lambda timeout=timeout: once(timeout), timeout
                            )
                        except CeilingExceeded:
                            # Only the attempt expired. Total deadline/cancel wins,
                            # otherwise use exactly the one temporary retry.
                            budget.check()
                            raise Temporary("Provider attempt timed out.") from None
                    return replace(reply, prior_attempts=attempts - 1)
                except Temporary:
                    if attempt:
                        raise
        except (_ClientError, Invalid, Stopped) as error:
            error.attempts = attempts
            raise

    def _once(self, request, *, timeout=None):
        http_request = urllib.request.Request(
            self.url,
            data=json.dumps(request, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self._key}",
                "Content-Type": "application/json",
            },
        )
        try:
            with open_request(
                http_request, timeout=timeout or self.timeout
            ) as response:
                raw = response.read(1048577)
                if len(raw) > 1048576:
                    raise Invalid("response exceeds limit")
        except urllib.error.HTTPError as e:
            with e:  # the error carries the response body; close it once read
                e.read(1024)
                detail = "provider request failed"
            kind = (
                Temporary
                if e.code == 429 or e.code >= 500
                else Fatal
                if e.code in (401, 402, 403)
                else Rejected
            )
            raise kind(f"HTTP {e.code}: {detail}", e.code) from None
        except (
            urllib.error.URLError,
            http.client.HTTPException,
            OSError,
        ):  # timeouts and network trouble
            raise Temporary("Provider network error.") from None
        try:
            body = json.loads(raw)
        except ValueError:
            raise Invalid("unreadable JSON response") from None
        if not isinstance(body, dict):
            raise Invalid("the response is not a JSON object")
        usage = body.get("usage")
        usage = usage if isinstance(usage, dict) else {}
        tokens = [usage.get("input_tokens"), usage.get("output_tokens")]
        tin, tout = (t if type(t) is int and t >= 0 else None for t in tokens)
        return Reply(
            body.get("answers"),
            body.get("model"),
            tin,
            tout,
            finite_cost(usage.get("cost")),
        )
