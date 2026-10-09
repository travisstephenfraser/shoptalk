"""Claude through Anthropic's Messages API, with Citations so an answer points at its source.

Stdlib HTTP, following pepeclass/assign5-multiagent/pipeline/claude.py (same author). The key never
reaches an error message.
"""

import http.client
import json
import urllib.error
import urllib.request

URL = "https://api.anthropic.com/v1/messages"
VERSION = "2023-06-01"
MODEL = "claude-haiku-5-5"


class Failed(Exception):
    """The call produced no usable answer: an HTTP error, no reply, a refusal, or a cut-off answer."""


def document(chunk):
    """One chunk as a plain-text document Claude can cite. The title is the chunk id."""
    return {
        "type": "document",
        "source": {
            "type": "text",
            "media_type": "text/plain",
            "data": f"{chunk['title']} | {chunk['section']}\n{chunk['body']}",
        },
        "title": chunk["id"],
        "citations": {"enabled": True},
    }


def whole_corpus_body(question, chunks, system, *, max_tokens=1024):
    """The no-retrieval baseline: every chunk in one request, in the order given, then the question."""
    return {
        "model": MODEL,
        "max_tokens": max_tokens,
        "thinking": {"type": "disabled"},
        "system": system,
        "messages": [
            {
                "role": "user",
                "content": [
                    *(document(c) for c in chunks),
                    {"type": "text", "text": question},
                ],
            }
        ],
    }


class Client:
    def __init__(self, api_key, *, url=URL, timeout=8):
        if not api_key:
            raise ValueError("no Anthropic key: set ANTHROPIC_API_KEY")
        self._key, self.url, self.timeout = api_key, url, timeout

    def __repr__(self):
        return f"claude.Client(url={self.url!r}, timeout={self.timeout})"

    def _scrub(self, text):
        return text.replace(self._key, "[removed]")

    def messages(self, body):
        """The content blocks of one completed answer."""
        request = urllib.request.Request(
            self.url,
            data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
            headers={
                "x-api-key": self._key,
                "anthropic-version": VERSION,
                "content-type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                answer = json.loads(response.read())
        except urllib.error.HTTPError as e:
            with e:
                detail = self._scrub(e.read().decode("utf-8", "replace"))[:300]
            raise Failed(f"HTTP {e.code}: {detail}") from None
        except (
            urllib.error.URLError,
            http.client.HTTPException,
            OSError,
            ValueError,
        ) as e:
            raise Failed(
                self._scrub(f"no usable reply: {type(e).__name__}: {e}")[:300]
            ) from None
        if not isinstance(answer, dict) or not isinstance(answer.get("content"), list):
            raise Failed("the reply holds no content")
        if answer.get("stop_reason") in ("refusal", "max_tokens"):
            raise Failed(f"the answer stopped early: {answer['stop_reason']}")
        return answer["content"]
