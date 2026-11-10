"""The server-owned session script: the only lines session mode accepts.

Session mode (`python -m app.web --mode session`) is for outside participants. Ask accepts only
`questions` (each line or one of its re-say variants), a board post only `board_questions`
(including edited drafts), and a board answer only `board_replies`. Matching ignores case and runs
of whitespace and nothing else: punctuation, numbers and units must match as written.

The catalog is drafted from `corpus/` and `evals/first_signal.jsonl` only; loading it reads the
catalog file and nothing else.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from app.paths import resource_path

KINDS = ("questions", "board_questions", "board_replies")
TOP = {"version", "status", "note", "roster", *KINDS}
ENTRY = {"id", "source", "text", "variants"}


def normalise(text: str) -> str:
    """Lower-case and collapse whitespace; nothing else changes."""
    return " ".join(text.lower().split())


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

    def _index(self, kind: str) -> dict[str, str]:
        if kind not in KINDS:
            raise ValueError(f"kind is one of {', '.join(KINDS)}")
        return {
            normalise(said): line.id
            for line in getattr(self, kind)
            for said in (line.text, *line.variants)
        }

    def match(self, text: str, *, kind: str = "questions") -> str | None:
        """The id of the scripted line `text` says, or None."""
        return self._index(kind).get(normalise(text))

    def match_any(self, text: str) -> str | None:
        """For a transcript, whose destination (Ask, a post, a reply) the server does not know."""
        for kind in KINDS:
            found = self.match(text, kind=kind)
            if found is not None:
                return found
        return None

    def script(self) -> dict:
        """The canonical lines a client offers as choices: ids and text, no variants."""
        return {
            kind: [{"id": line.id, "text": line.text} for line in getattr(self, kind)]
            for kind in KINDS
        }


def _lines(rows, kind, seen_ids) -> tuple[Line, ...]:
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"{kind} must be a non-empty list")
    lines, said = [], set()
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
            if normalise(text) in said:
                raise ValueError(f"{kind}: one line is scripted twice")
            said.add(normalise(text))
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
