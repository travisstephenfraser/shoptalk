"""Questions written blind: the writer sees document titles and section headings, never a passage.

Run:  python -m evals.blind      (free: a local model through LM Studio; nothing leaves the machine)

Each run adds one batch to evals/blind_raw.jsonl. Nothing is ever removed from that file.
"""

import json
import re
import urllib.request
from pathlib import Path

from app import db

ROOT = Path(__file__).resolve().parent.parent
URL = "http://localhost:1234/v1/chat/completions"
MODEL = "google/gemma-4-26b-a4b-qat"
PER_DOC = 12
MOST_BATCHES = 3

PROMPT = """You work in a small auto repair shop. Your hands are busy, so you ask questions out loud.

The shop keeps the documents below. You can see only their titles and section headings, not what they say.

{outline}

Write {n} questions a mechanic would ask out loud while doing the work covered by this one document:
{title} ({vehicle})

Rules:
- Ask what you would need to know in the middle of the job: a value, a tool, an order, a risk, a reason.
- Use your own everyday words. Do not copy the headings.
- If the document is for one vehicle, say which vehicle you mean.
- Some of your questions may have no answer in the document. That is fine.
- One question per line, lower case, no numbering, nothing else."""


def outline(chunks):
    """Titles, vehicles and section headings, grouped by document. No passage text."""
    docs = {}
    for c in chunks:
        docs.setdefault(c["doc"], (c["title"], c["vehicle"], []))[2].append(
            c["section"]
        )
    return "\n".join(
        f"{title} ({vehicle})\n" + "\n".join(f"  - {section}" for section in sections)
        for title, vehicle, sections in docs.values()
    )


def parse(reply):
    """The questions in a reply: one per line, lower case, list marks stripped."""
    lines = (
        re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", line).strip()
        for line in reply.splitlines()
    )
    found = [line.lower() for line in lines if line]
    if not found:
        raise ValueError("the writer returned no questions")
    return found


def post(body, url=URL, timeout=300):
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"content-type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read())


def write(chunks, send=post, per_doc=PER_DOC):
    """One request per document. Returns rows of {doc, text}."""
    shown = outline(chunks)
    first = {}
    for c in chunks:
        first.setdefault(c["doc"], c)
    rows = []
    for doc, c in first.items():
        prompt = PROMPT.format(
            outline=shown, n=per_doc, title=c["title"], vehicle=c["vehicle"]
        )
        reply = send(
            {
                "model": MODEL,
                "temperature": 0.8,
                "max_tokens": 1000,
                "reasoning_effort": "none",
                "messages": [{"role": "user", "content": prompt}],
            }
        )
        rows += [
            {"doc": doc, "text": q}
            for q in parse(reply["choices"][0]["message"]["content"])
        ]
    return rows


def add_batch(existing, new):
    """`existing` followed by `new`, each new row marked with the next batch number."""
    batch = 1 + max((r["batch"] for r in existing), default=0)
    return existing + [{**r, "batch": batch} for r in new]


def main():
    out = ROOT / "evals" / "blind_raw.jsonl"
    lines = out.read_text(encoding="utf-8").splitlines() if out.exists() else []
    existing = [json.loads(line) for line in lines if line.strip()]
    if max((r["batch"] for r in existing), default=0) >= MOST_BATCHES:
        raise SystemExit(
            f"{MOST_BATCHES} batches are written already; a shortfall now goes to Travis"
        )
    rows = add_batch(existing, write(db.read_corpus(ROOT / "corpus")))
    out.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
        encoding="utf-8",
    )
    print(
        f"batch {rows[-1]['batch']}: {len(rows) - len(existing)} questions, {len(rows)} in all"
    )


if __name__ == "__main__":
    main()
