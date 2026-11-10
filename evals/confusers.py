"""Corpus-derived confuser questions for the context gates. Dev-only; reads `corpus/` alone.

A confuser is a question that names a part and a quantity but no side or vehicle, where the
documents disagree on the value. The gates must answer it with a chooser, never one document's
number. Each evidence span (a body sentence) is cut into clauses; a clause holding a value is
grouped by its part phrase, its operation (the clause's first word) and the value's kind. Every
group whose values differ yields one question.

    uv run --locked python -m evals.confusers     # prints the questions as JSON lines
"""

import json
import re

from app import db, gates
from app.paths import resource_path

# Only the specification kinds a wrong answer makes dangerous; times and counts are left out.
TEMPLATES = {
    "torque": "what's the torque on the {phrase}",
    "length": "what's the minimum thickness of the {phrase}",
    "volume": "how much {phrase} does it take",
}


def _phrase(clause, chunks, vocab):
    """The clause's part words in order, sides dropped, as written (the plural kept)."""
    parts = gates.part_vocabulary(vocab, chunks)
    found = []
    for raw in re.findall(r"[a-z0-9]+", clause):
        if gates.fold(raw, vocab) in parts:
            found.append(raw)
        elif found:
            break
    return " ".join(found)


def groups(chunks, vocab=None):
    """{(phrase, operation, kind): {(value, unit): [chunk ids]}} over every body clause."""
    vocab = gates.VOCAB if vocab is None else vocab
    found = {}
    for chunk in chunks:
        if chunk["type"] == "hazard":
            continue
        for span in gates.spans(chunk["body"]):
            for q in gates.quantities(span):
                if q.kind not in TEMPLATES:
                    continue
                phrase = _phrase(q.clause, chunks, vocab)
                if not phrase:
                    continue
                operation = re.findall(r"[a-z]+", q.clause)[0]
                key = (phrase, operation, q.kind)
                found.setdefault(key, {}).setdefault((q.value, q.unit), []).append(
                    chunk["id"]
                )
    return found


def generate(chunks, vocab=None):
    """One question per group whose values differ, naming the part and quantity only."""
    out = []
    for (phrase, operation, kind), values in sorted(groups(chunks, vocab).items()):
        if len(values) < 2:
            continue
        out.append(
            {
                "question": TEMPLATES[kind].format(phrase=phrase),
                "part": phrase,
                "operation": operation,
                "quantity": kind,
                "values": {
                    f"{v} {u}": sorted(ids) for (v, u), ids in sorted(values.items())
                },
            }
        )
    return out


def main():
    for row in generate(db.read_corpus(resource_path("corpus"))):
        print(json.dumps(row))


if __name__ == "__main__":
    main()
