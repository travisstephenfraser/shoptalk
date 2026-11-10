"""Frozen copy of Patrick's context gates from `app/pipeline.py` at 1804fef.

Copied verbatim so the rebuilt gates in `app/gates.py` can be measured against them case by case.
The only change is that the methods became plain functions taking `chunks` explicitly where they
read `self.chunks`. Never edit this file to match new behaviour; it is the measuring instrument.
"""

import re

from app import jev, retrieve

PARTS = frozenset(
    [
        "brake",
        "oil",
        "battery",
        "filter",
        "pad",
        "pads",
        "piston",
        "caliper",
        "rotor",
        "lug",
        "plug",
        "terminal",
        "bracket",
    ]
)
SIDES = frozenset(["front", "rear", "left", "right"])
# Whole-document quotation bypasses generation, so accept only positively named
# title components plus this small request vocabulary, not arbitrary body words.
WHOLE_JOB_WORDS = frozenset(
    [
        "walk",
        "through",
        "start",
        "finish",
        "end",
        "steps",
        "procedure",
        "replace",
        "replacement",
        "change",
        "install",
        "installation",
        "job",
        "please",
        "explain",
        "all",
        "entire",
        "full",
        "complete",
    ]
)


def _context(text: str, chunk: dict, chunks: list[dict]) -> bool:
    words = set(retrieve.terms(text))
    context = set(retrieve.terms(jev.passage_text(chunk)))
    if not (words & (PARTS | SIDES)) <= context:
        return False
    vehicle = chunk["vehicle"].lower()
    # Full explicit vehicle patterns, including unknown vehicles, fail closed.
    named = re.findall(r"\b([a-z]+\s+(?:sedan|pickup|truck|van|suv))\b", text.lower())
    generic_vehicle = vehicle == "all vehicles"
    named = [v for v in named if v.split()[0] not in retrieve.STOPWORDS]
    if not generic_vehicle and named and any(v != vehicle for v in named):
        return False
    for other in chunks:
        for name in other["vehicle"].lower().split():
            if (
                not generic_vehicle
                and name
                not in {"sedan", "pickup", "truck", "van", "suv", "all", "vehicles"}
                and name in words
                and name not in vehicle.split()
            ):
                return False
    return True


def _unambiguous(text: str, chunk: dict, chunks: list[dict]) -> bool:
    words = set(retrieve.terms(text))
    targets = words & PARTS
    docs = {
        c["doc"]
        for c in chunks
        if c["type"] != "hazard"
        and _context(text, c, chunks)
        and targets <= set(retrieve.terms(jev.passage_text(c)))
    }
    return len(docs) <= 1 and (not docs or chunk["doc"] in docs)


def _whole_job_matches(text: str, chunk: dict) -> bool:
    def words(value):
        plurals = {
            "pads": "pad",
            "brakes": "brake",
            "filters": "filter",
            "batteries": "battery",
        }
        return {plurals.get(word, word) for word in retrieve.terms(value)}

    requested = words(text)
    title = words(chunk["title"])
    required = title & (PARTS | SIDES)
    return (
        bool(required)
        and required <= requested
        and requested <= (title | words(chunk["vehicle"]) | WHOLE_JOB_WORDS)
    )


def gate(text: str, chunk: dict, chunks: list[dict]) -> str:
    """The reason Patrick's pipeline recorded for a pick, in its order: "ok" when it passed both."""
    if not _context(text, chunk, chunks):
        return "context_mismatch"
    if chunk["type"] != "hazard" and not _unambiguous(text, chunk, chunks):
        return "ambiguous_job"
    return "ok"
