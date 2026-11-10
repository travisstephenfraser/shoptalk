"""The server-owned session script: the only lines session mode accepts.

Session mode (`python -m app.web --mode session`) is for outside participants. Ask accepts only
`questions` (each line or one of its re-say variants), a board post only `board_questions`
(including edited drafts), and a board answer only `board_replies`. Matching folds what a
transcriber varies and nothing else (`normalise`): case, spacing, punctuation and "what's" versus
"what is". The words, numbers and units must still be the scripted ones, so a match is always a
catalog line. The device applies the identical rule (`scriptKey` in web/src/lib/operation.ts); both
are tested against tests/fixtures/script-key-cases.json.

The catalog is drafted from `corpus/` and `evals/first_signal.jsonl` only; loading it reads the
catalog file and nothing else.
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path

from app.paths import resource_path

KINDS = ("questions", "board_questions", "board_replies")
TOP = {"version", "status", "note", "roster", *KINDS}
ENTRY = {"id", "source", "text", "variants"}


_WHATS = re.compile(r"\bwhat's\b", re.ASCII)
_OTHER = re.compile(r"[^a-z0-9' ]+")
# What a transcriber or a typist varies in a scripted line: ASCII letters and digits, plain
# whitespace, sentence punctuation, hyphens and straight or curly quotes. Any other character
# (another script, a symbol, markup) is not a variation of a scripted line.
_ADMISSIBLE = re.compile(
    "[A-Za-z0-9 \t\n\r.,?!;:'\"\u2018\u2019\u201c\u201d-]*", re.ASCII
)


def normalise(text: str) -> str:
    """The match key. Text holding any character outside the admissible set has the empty key,
    which no line has. Otherwise: lower-case; curly apostrophes become straight; the word what's
    becomes what is; apostrophes are dropped; every other character outside a-z, 0-9 and space
    becomes a space; spaces collapse.

    Must stay identical to `scriptKey` in web/src/lib/operation.ts."""
    if not _ADMISSIBLE.fullmatch(text):
        return ""
    folded = text.lower().replace("\u2018", "'").replace("\u2019", "'")
    folded = _OTHER.sub(" ", _WHATS.sub("what is", folded)).replace("'", "")
    return " ".join(folded.split())


@dataclass(frozen=True)
class Line:
    id: str
    text: str
    variants: tuple[str, ...]
    state: str | None = None


@dataclass(frozen=True)
class Catalog:
    version: str
    status: str
    roster: str
    questions: tuple[Line, ...]
    board_questions: tuple[Line, ...]
    board_replies: tuple[Line, ...]

    def _index(self, kind: str) -> dict[str, Line]:
        if kind not in KINDS:
            raise ValueError(f"kind is one of {', '.join(KINDS)}")
        return {
            normalise(said): line
            for line in getattr(self, kind)
            for said in (line.text, *line.variants)
        }

    def resolve(self, text: str, *, kind: str = "questions") -> Line | None:
        """The scripted line `text` says, or None. Callers use the line's own `text` from here on
        (model calls, storage, transcripts), never the input that matched it."""
        key = normalise(text)
        return self._index(kind).get(key) if key else None

    def match(self, text: str, *, kind: str = "questions") -> str | None:
        """The id of the scripted line `text` says, or None."""
        line = self.resolve(text, kind=kind)
        return line.id if line else None

    def resolve_any(self, text: str) -> Line | None:
        """For a transcript, whose destination (Ask, a post, a reply) the server does not know."""
        for kind in KINDS:
            found = self.resolve(text, kind=kind)
            if found is not None:
                return found
        return None

    def match_any(self, text: str) -> str | None:
        line = self.resolve_any(text)
        return line.id if line else None

    def script(self) -> dict:
        """The lines a client offers: each line's id, its canonical text (the choice shown and the
        text sent) and its approved variants, so the device maps any approved form it hears or
        is typed to that line. The server still resolves whatever is sent itself."""
        return {
            kind: [
                {"id": line.id, "text": line.text, "variants": list(line.variants)}
                for line in getattr(self, kind)
            ]
            for kind in KINDS
        }


def _lines(rows, kind, seen_ids) -> tuple[Line, ...]:
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"{kind} must be a non-empty list")
    lines, said = [], {}  # normalised text -> the line that says it
    for row in rows:
        # Ask lines also name the answer state they are written to reach.
        required = ENTRY | ({"state"} if kind == "questions" else set())
        if not isinstance(row, dict) or set(row) != required:
            raise ValueError(
                f"each {kind} entry needs exactly {', '.join(sorted(required))}"
            )
        texts = (
            [row["text"], *row["variants"]]
            if isinstance(row["variants"], list)
            else None
        )
        if texts is None or not all(isinstance(t, str) and t.strip() for t in texts):
            raise ValueError(f"{kind}: every line and variant is a non-empty string")
        if not isinstance(row["id"], str) or not row["id"] or row["id"] in seen_ids:
            raise ValueError(f"{kind}: ids must be unique non-empty strings")
        seen_ids.add(row["id"])
        for text in texts:
            # A variant may fold onto its own line; two lines may never fold together.
            if said.setdefault(normalise(text), row["id"]) != row["id"]:
                raise ValueError(f"{kind}: one line is scripted twice")
        lines.append(
            Line(row["id"], row["text"], tuple(row["variants"]), row.get("state"))
        )
    return tuple(lines)


def load(path: Path | None = None) -> Catalog:
    path = (
        resource_path("prompts/session-catalog-v1.json") if path is None else Path(path)
    )
    with open(path, encoding="utf-8") as stream:
        raw = json.load(stream)
    if not isinstance(raw, dict) or set(raw) != TOP:
        raise ValueError(f"the catalog has exactly {', '.join(sorted(TOP))}")
    for key in ("version", "status", "roster"):
        if not isinstance(raw[key], str) or not raw[key].strip():
            raise ValueError(f"catalog {key} must be a non-empty string")
    seen: set[str] = set()
    return Catalog(
        raw["version"],
        raw["status"],
        raw["roster"],
        *(_lines(raw[kind], kind, seen) for kind in KINDS),
    )
