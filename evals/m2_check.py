"""Where milestone 2 stands, and how hard the questions are for keyword search alone.

Run:  python -m evals.m2_check                  (free: no model is called)
      python -m evals.m2_check --sample <word>  (20 new rows with their gold passages, for a person)

Before the split is locked it scores the whole pool. After, it scores the dev rows only.
"""

import hashlib
import json
import re
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from app import db, retrieve
from evals import questions, score, split

ROOT = Path(__file__).resolve().parent.parent
K = 12
EASY = (
    0.85  # milestone 1: keyword top 1 was 17 of 20, on questions that named no vehicle
)
SAMPLE = 20


def keyword_report(rows, conn, k=K, strip=()):
    """Recall at k and top 1 for the answerable rows, overall and by kind and by writer.

    `strip` is a set of words taken out of each question before the search.
    Returns (lines, top 1 hits, answerable rows).
    """
    answerable = [r for r in rows if r["gold"]]
    if not answerable:
        raise ValueError("no answerable rows, so there is nothing to score")
    marks = {}
    for r in answerable:
        text = " ".join(
            w for w in re.findall(r"[a-z0-9]+", r["text"]) if w not in strip
        )
        ids = [c["id"] for c in retrieve.shortlist(conn, text, k)]
        marks[r["id"]] = (
            bool(set(ids) & set(r["gold"])),
            bool(ids) and ids[0] in r["gold"],
        )
    groups = {"all": answerable}
    for r in answerable:
        groups.setdefault(f"kind {r['kind']}", []).append(r)
        groups.setdefault(f"by {r['by']}", []).append(r)
    lines = [
        f"{name:<20}recall at {k} {score.rate(sum(marks[r['id']][0] for r in group), len(group))}"
        f" | top 1 {score.rate(sum(marks[r['id']][1] for r in group), len(group))}"
        for name, group in groups.items()
    ]
    return lines, sum(top for _, top in marks.values()), len(answerable)


def sample_ids(rows, salt, n=SAMPLE):
    """The ids of `n` new answerable rows, picked by salted hash so the choice is nobody's."""
    rank = lambda row_id: hashlib.sha256(f"{salt}:{row_id}".encode("utf-8")).hexdigest()
    fresh = [r["id"] for r in rows if r["gold"] and r["by"] != "m1"]
    return sorted(sorted(fresh, key=rank)[:n])


def sample(rows, chunks, salt, n=SAMPLE):
    """The picked rows, each with its gold passages, for a person to read."""
    by_id = {c["id"]: c for c in chunks}
    picked = set(sample_ids(rows, salt, n))
    return "\n\n".join(
        f"{r['id']}  {r['text']}\n"
        + "\n".join(
            f"  -> {g}: {by_id[g]['title']} | {by_id[g]['section']}\n     {by_id[g]['body']}"
            for g in r["gold"]
        )
        for r in rows
        if r["id"] in picked
    )


def label_check(rows, path, n=SAMPLE):
    """(agreed, checked) from the saved verdicts, or None if they are not the picked sample."""
    if not Path(path).exists():
        return None
    saved = json.loads(Path(path).read_text(encoding="utf-8"))
    verdicts = saved.get("rows", {})
    picked = bool(saved.get("salt")) and sorted(verdicts) == sample_ids(
        rows, saved["salt"], n
    )
    if not picked or not all(type(v) is bool for v in verdicts.values()):
        return None
    return sum(verdicts.values()), len(verdicts)


def status(root=ROOT):
    """(label, done) for each thing milestone 2 still needs from a command or a person."""
    evals, p = Path(root) / "evals", split.paths(root)
    read = lambda path: questions.read(path) if path.exists() else []
    rows = split.structure_rows(root) if p["pool"].exists() or p["dev"].exists() else []
    labels = label_check(rows, evals / "label_check.json")
    checked = sum(bool(a.get("checked_by")) for a in read(evals / "anchor.jsonl"))
    spoken = read(evals / "spoken" / "manifest.jsonl")
    recorded = sum((evals / "spoken" / s["file"]).exists() for s in spoken)
    return [
        (
            f"gold labels checked by a person: {score.rate(*labels) if labels else 'not yet'}",
            bool(labels),
        ),
        ("split locked", p["lock"].exists()),
        (
            f"anchor answers checked against the PDF by a person: {checked} of 8",
            checked == 8,
        ),
        (f"spoken questions recorded: {recorded} of 10", recorded == 10),
    ]


def main(args):
    (ROOT / "data").mkdir(exist_ok=True)
    path = ROOT / "data" / "m2.db"
    counts = db.ingest(ROOT / "corpus", path)
    chunks = db.read_corpus(ROOT / "corpus")
    locked = split.paths()["lock"].exists()
    if args[:1] == ["--sample"]:
        if locked or len(args) != 2:
            sys.exit(
                "usage, before the lock only: python -m evals.m2_check --sample <word>"
            )
        print(sample(split.structure_rows(), chunks, args[1]))
        return 0
    rows = split.load("dev") if locked else split.structure_rows()
    vehicles = {
        questions.vehicle_word(c["vehicle"])
        for c in chunks
        if c["vehicle"] not in ("", questions.SHARED)
    }
    print(f"corpus: {sum(counts.values())} chunks")
    with closing(sqlite3.connect(path)) as conn:
        bare, top, answerable = keyword_report(rows, conn, strip=vehicles)
        asked, _, _ = keyword_report(rows, conn)
    where = "the dev rows" if locked else "the whole pool, before the lock"
    print(f"keyword search alone on {where}, vehicle word taken out of the question:")
    print("\n".join(f"  {line}" for line in bare))
    print("the same with the question as asked (the index does not hold the vehicle):")
    print("\n".join(f"  {line}" for line in asked))
    easy = not locked and top / answerable >= EASY
    if easy:
        print(
            f"top 1 is {top}/{answerable} with the vehicle word out: no harder than milestone 1 (17/20)."
        )
    todo = status()
    for label, done in todo:
        print(f"[{'x' if done else ' '}] {label}")
    return 1 if easy or not all(done for _, done in todo) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
