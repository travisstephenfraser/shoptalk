"""Crew words for Docs search: shop slang mapped to the words the documents use.

This widens `RealServices.search` and nothing else. `retrieve.ALIASES` also feeds Ask's shortlist
and the gates, so a crew word never goes there; nothing in `retrieve` or `gates` imports this.
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path

from app import retrieve
from app.paths import resource_path

_TERM = re.compile(r"[a-z0-9]+")
_MEANING = re.compile(r"[a-z0-9]+( [a-z0-9]+)*")


@dataclass(frozen=True)
class Glossary:
    version: str
    note: str
    terms: dict[str, tuple[str, ...]]


VERSION = "glossary-v1"


def _field(entry, key, where):
    if not isinstance(entry, dict) or key not in entry:
        raise ValueError(f"{where} has no {key!r}")
    return entry[key]


def load(path: Path | None = None) -> Glossary:
    path = resource_path("prompts/glossary-v1.json") if path is None else Path(path)
    raw = json.loads(path.read_text(encoding="utf-8"))
    version = _field(raw, "version", "glossary")
    if version != VERSION:
        raise ValueError(f"glossary version must be {VERSION!r}, not {version!r}")
    note = _field(raw, "note", "glossary")
    entries = _field(raw, "terms", "glossary")
    if not isinstance(note, str) or not isinstance(entries, list):
        raise ValueError("glossary note is text and its terms are a list")
    terms: dict[str, tuple[str, ...]] = {}
    for entry in entries:
        term = _field(entry, "term", "crew word entry")
        means = _field(entry, "means", f"crew word {term!r}")
        if not isinstance(term, str) or not _TERM.fullmatch(term):
            raise ValueError(f"crew word must be one lower-case word: {term!r}")
        if term in retrieve.STOPWORDS:
            raise ValueError(f"crew word is a stopword: {term!r}")
        # An alias already widens Ask; a crew word of the same spelling would hide which applies.
        if term in retrieve.ALIASES:
            raise ValueError(f"crew word is an Ask alias: {term!r}")
        if term in terms:
            raise ValueError(f"duplicate crew word: {term!r}")
        if not isinstance(means, list) or not means:
            raise ValueError(f"crew word {term!r} has no meanings")
        for m in means:
            if not isinstance(m, str) or not _MEANING.fullmatch(m):
                raise ValueError(f"bad meaning for {term!r}: {m!r}")
        terms[term] = tuple(means)
    return Glossary(version, note, terms)
