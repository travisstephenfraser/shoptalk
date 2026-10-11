"""Question rows: what a row may hold, and every way an authored row can be wrong."""

import json
import re
from pathlib import Path

KINDS = ("paraphrase", "direct", "confuser", "unanswerable")
TYPES = ("train", "task", "step", "hazard", "other")
BY = ("m1", "author", "blind")
SUBS = {
    "confuser": (
        "front_rear",
        "cross_vehicle",
        "same_part_other_job",
        "two_values",
        "cross_reference",
        "synthetic_vs_real",
    ),
    "unanswerable": ("off_topic", "job_absent", "detail_absent"),
}
REQUIRED = ("id", "kind", "type", "text", "gold", "by")
OPTIONAL = ("sub", "job")
SHARED = "all vehicles"


def read(path):
    """The rows of a .jsonl file, in file order."""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def vehicle_word(vehicle):
    """The one word a question uses to name a vehicle: 'tarn' for 'Tarn sedan'."""
    return vehicle.split()[0].lower()


def _owner(chunk):
    """The vehicle word of a chunk whose document is for one vehicle, else None."""
    return (
        vehicle_word(chunk["vehicle"]) if chunk["vehicle"] not in ("", SHARED) else None
    )


def _row_problems(row, by_id, named):
    if row["kind"] not in KINDS:
        yield f"kind {row['kind']!r} is not one of {KINDS}"
    if row["type"] not in TYPES:
        yield f"type {row['type']!r} is not one of {TYPES}"
    if row["by"] not in BY:
        yield f"by {row['by']!r} is not one of {BY}"
    text, gold = row["text"], row["gold"]
    if not isinstance(text, str) or not text or text != text.strip().lower():
        yield "the text must be non-empty, lower case, with no space at either end"
        return
    if not isinstance(gold, list) or len(set(gold)) != len(gold):
        yield "gold must be a list with no repeats"
        return
    unknown = [g for g in gold if g not in by_id]
    if unknown:
        yield f"gold names chunks that do not exist: {unknown}"
        return
    if (row["kind"] == "unanswerable") != (not gold):
        yield "an unanswerable row has an empty gold list, and no other row does"
    if row["type"] == "other" and row["kind"] != "unanswerable":
        yield "type 'other' is for unanswerable rows"
    allowed = SUBS.get(row["kind"])
    if allowed is None and "sub" in row:
        yield f"a {row['kind']} row takes no sub"
    if allowed is not None and row.get("sub") not in allowed:
        yield f"sub must be one of {allowed}"
    if "job" in row and (
        row["type"] != "task" or row["job"] not in {by_id[g]["doc"] for g in gold}
    ):
        yield "job is for a task row and names the document of one of its gold chunks"
    spoken = set(re.findall(r"[a-z0-9]+", text)) & named
    owners = {_owner(by_id[g]) for g in gold} - {None}
    if len(spoken) > 1:
        yield f"the question names more than one vehicle: {sorted(spoken)}"
    elif owners - spoken:
        yield (
            f"gold has a passage for the {sorted(owners - spoken)[0]}, "
            "so the question must name that vehicle and no other"
        )


def problems(rows, chunks):
    """Every authoring error in `rows`, one readable line each. Empty when the set is sound."""
    by_id = {c["id"]: c for c in chunks}
    named = {_owner(c) for c in chunks} - {None}
    found, ids, texts = [], set(), set()
    for n, row in enumerate(rows, 1):
        name = row.get("id") or f"row {n}"
        missing = [f for f in REQUIRED if f not in row]
        extra = sorted(set(row) - set(REQUIRED) - set(OPTIONAL))
        if missing or extra:
            found.append(f"{name}: missing fields {missing}, unknown fields {extra}")
            continue
        if str(row["id"]) in ids:
            found.append(f"{name}: the id is used twice")
        if str(row["text"]) in texts:
            found.append(f"{name}: the same question appears twice")
        ids.add(str(row["id"]))
        texts.add(str(row["text"]))
        found.extend(
            f"{name}: {problem}" for problem in _row_problems(row, by_id, named)
        )
    return found


def check(rows, chunks):
    """Raise with every problem listed. Run before any row is scored."""
    found = problems(rows, chunks)
    if found:
        raise ValueError("\n".join(found))


def vehicle_gap(rows, chunks):
    """How often a question names a vehicle: (answerable rows, on-topic unanswerable rows).

    If the two rates differ, "names a vehicle" tells an answerable question from an unanswerable
    one, and a pipeline can refuse correctly without reading a passage.
    """
    named = {_owner(c) for c in chunks} - {None}
    names = lambda row: bool(set(re.findall(r"[a-z0-9]+", row["text"])) & named)
    rate = lambda group: sum(map(names, group)) / len(group) if group else 0.0
    answerable = [r for r in rows if r["gold"]]
    absent = [r for r in rows if not r["gold"] and r.get("sub") != "off_topic"]
    return rate(answerable), rate(absent)
