"""The rule that keeps paraphrase rows honest.

A paraphrase may share with its answer passage only words on the exempt list: part, tool, fluid
and vehicle names, and side words. Words are compared the way the search index compares them, so
`bolts` and `bolt` are one word.
"""

import sqlite3
from contextlib import contextmanager
from pathlib import Path

from app import retrieve


@contextmanager
def _index(text):
    """A function that says whether a search term occurs in `text`, as the search index would."""
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute(
            "create virtual table t using fts5(text, tokenize='porter unicode61')"
        )
        conn.execute("insert into t values (?)", (text,))
        yield (
            lambda term: (
                conn.execute(
                    "select 1 from t where t match ?", (f'"{term}"',)
                ).fetchone()
                is not None
            )
        )
    finally:
        conn.close()


def own_terms(question, exempt):
    """The question's search terms that are not exempt: the words that make it a paraphrase."""
    with _index(" ".join(exempt)) as is_exempt:
        return [t for t in dict.fromkeys(retrieve.terms(question)) if not is_exempt(t)]


def shared(question, chunk, exempt):
    """The question's non-exempt terms that also occur in the chunk's heading or body."""
    with _index(f"{chunk['section']}\n{chunk['body']}") as in_chunk:
        return [t for t in own_terms(question, exempt) if in_chunk(t)]


def problems(rows, chunks, exempt):
    """One line for each way a paraphrase row breaks the rule."""
    by_id = {c["id"]: c for c in chunks}
    found = []
    for row in rows:
        if row["kind"] != "paraphrase":
            continue
        if not own_terms(row["text"], exempt):
            found.append(
                f"{row['id']}: every word is exempt, so this is a direct question"
            )
        for gold in row["gold"]:
            words = shared(row["text"], by_id[gold], exempt)
            if words:
                found.append(f"{row['id']}: shares {words} with {gold}")
    return found


def read_exempt(path):
    """The exempt words: one per line, `#` starts a comment."""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.startswith("#")]
