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
from dataclasses import dataclass

MODEL = "jev-1.13.0"  # pinned; jev-latest is an alias that moves
URL = "https://api.typesafe.ai/v1/systemone"
SHAPES = ("options", "state")
BEARER = re.compile(r"Bearer\s+[A-Za-z0-9._~+/=-]+")


class _ClientError(Exception):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status  # the HTTP status, or None when no response came back


class Temporary(_ClientError):
    """429, 5xx, a timeout or network trouble. Tried once more, then raised."""


class Fatal(_ClientError):
    """401, 402, 403: the key or the account is the problem."""


class Rejected(_ClientError):
    """Any other 4xx: the server refused this request as sent."""


class Invalid(Exception):
    """A reply that cannot be trusted as an answer to the request. Nothing downstream may read it."""


@dataclass(frozen=True)
class Reply:
    answers: object
    model: object
    input_tokens: int | None
    output_tokens: int | None


def _digest(*parts):
    return hashlib.sha256(":".join(parts).encode()).hexdigest()


def _shuffled(options, text, salt):
    """A repeatable option order derived from the question, so no option is always first."""
    return dict(sorted(options.items(), key=lambda kv: _digest(salt, text, kv[0])))


def passage_text(chunk):
    return f"{chunk['title']} | {chunk['section']}\n{chunk['body']}"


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
    return {"state": state, "model": model, "questions": questions}, {
        tag: c["id"] for tag, c in tagged.items()
    }


def _probability(value):
    return type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 1


def validate(request, answers, model):
    """Raise Invalid unless `answers` is a complete, well-formed reply to `request` from the pinned model."""
    if model != request["model"]:
        raise Invalid(f"the reply names model {model!r}, not {request['model']}")
    if not isinstance(answers, dict) or not answers:
        raise Invalid("the reply holds no answers")
    for name, question in request["questions"].items():
        answer = answers.get(name)
        if not isinstance(answer, dict):
            raise Invalid(f"{name}: no answer")
        if question["type"] == "choice":
            options, probabilities = (
                set(question["criteria"]),
                answer.get("probabilities"),
            )
            if answer.get("choice") not in options:
                raise Invalid(
                    f"{name}: the choice {answer.get('choice')!r} is not one of the options"
                )
            if not isinstance(probabilities, dict) or set(probabilities) != options:
                raise Invalid(
                    f"{name}: the probabilities do not cover exactly the options"
                )
            if not all(_probability(p) for p in probabilities.values()):
                raise Invalid(f"{name}: a probability is not a number from 0 to 1")
        elif not _probability(answer.get("noul")):
            raise Invalid(f"{name}: the yes/no answer is not a number from 0 to 1")


def scrub(text, api_key):
    """Error text as it may be shown or saved: the key and any bearer token taken out."""
    if api_key:
        text = text.replace(api_key, "[removed]")
    return BEARER.sub("Bearer [removed]", text)


class Client:
    """One HTTPS request per question to TypeSafe, tried a second time after a temporary failure."""

    def __init__(self, api_key, *, url=URL, timeout=3):
        if not api_key:
            raise ValueError("no TypeSafe key: set TYPESAFE_API_KEY")
        self._key, self.url, self.timeout = api_key, url, timeout

    def __repr__(self):
        return f"jev.Client(url={self.url!r}, timeout={self.timeout})"

    def call(self, request):
        try:
            return self._once(request)
        except Temporary:
            return self._once(request)

    def _once(self, request):
        http_request = urllib.request.Request(
            self.url,
            data=json.dumps(request, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self._key}",
                "Content-Type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(http_request, timeout=self.timeout) as response:
                raw = response.read()
        except urllib.error.HTTPError as e:
            with e:  # the error carries the response body; close it once read
                detail = scrub(e.read().decode("utf-8", "replace"), self._key)[
                    :300
                ]  # scrub first, then cut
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
        ) as e:  # timeouts and network trouble
            raise Temporary(
                scrub(f"{type(e).__name__}: {e}", self._key)[:500]
            ) from None
        try:
            body = json.loads(raw)
        except ValueError as e:
            raise Temporary(f"unreadable response: {e}") from None
        if not isinstance(body, dict):
            raise Temporary("the response is not a JSON object")
        usage = body.get("usage")
        usage = usage if isinstance(usage, dict) else {}
        tokens = [usage.get("input_tokens"), usage.get("output_tokens")]
        tin, tout = (t if type(t) is int and t >= 0 else None for t in tokens)
        return Reply(body.get("answers"), body.get("model"), tin, tout)
