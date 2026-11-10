"""The shop's documents as chunks in SQLite, with a full-text index over title, heading and body.

One markdown file is one document. Its front matter names the title and the vehicle; each
`## [type] Heading` starts one chunk. Anything before the first heading is not a chunk.
"""

import re
import sqlite3
from collections import Counter
from pathlib import Path

# Bump whenever parse_doc or the index schema/tokenizer changes semantics.
INDEX_VERSION = "parser-1/schema-1"

TYPES = ("train", "task", "step", "hazard")
HEADING = re.compile(r"^## (.*)$")
TYPED = re.compile(r"^\[([a-z]+)\]\s+(\S.*)$")

SCHEMA = """
drop table if exists chunks;
drop table if exists chunks_fts;
create table chunks (
    id text primary key, doc text not null, title text not null, vehicle text not null,
    section text not null, type text not null, body text not null
);
create virtual table chunks_fts using fts5(id unindexed, text, tokenize='porter unicode61');
"""


def _front_matter(text, stem):
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---" or "---" not in lines[1:]:
        raise ValueError(
            f"{stem}: the file does not start with front matter between two --- lines"
        )
    end = lines.index("---", 1)
    meta = {
        key.strip(): value.strip()
        for key, _, value in (line.partition(":") for line in lines[1:end])
    }
    if not meta.get("title"):
        raise ValueError(f"{stem}: the front matter has no title")
    return meta, lines[end + 1 :]


def parse_doc(text, stem):
    """The chunks of one document, numbered from 1 in the order they appear."""
    meta, lines = _front_matter(text, stem)
    chunks: list[dict] = []
    for line in lines:
        heading = HEADING.match(line)
        if heading:
            typed = TYPED.match(heading.group(1).strip())
            if not typed or typed.group(1) not in TYPES:
                raise ValueError(
                    f"{stem}: heading {line!r} needs a type, one of {', '.join(TYPES)}, as in '## [step] Title'"
                )
            chunks.append(
                {
                    "id": f"{stem}#{len(chunks) + 1}",
                    "doc": stem,
                    "title": meta["title"],
                    "vehicle": meta.get("vehicle", ""),
                    "section": typed.group(2).strip(),
                    "type": typed.group(1),
                    "body": [],
                }
            )
        elif chunks:
            chunks[-1]["body"].append(line)
    for chunk in chunks:
        chunk["body"] = "\n".join(chunk["body"]).strip()
    return chunks


def read_corpus(corpus_dir):
    """Every chunk of every .md file directly inside `corpus_dir`, in file-name order."""
    return [
        c
        for path in sorted(Path(corpus_dir).glob("*.md"))
        for c in parse_doc(path.read_text(encoding="utf-8"), path.stem)
    ]


def ingest(corpus_dir, db_path):
    """Rebuild the database from every .md file in `corpus_dir`. Returns the chunk count for each type."""
    chunks = read_corpus(corpus_dir)
    conn = sqlite3.connect(db_path)
    try:
        with conn:
            conn.executescript(SCHEMA)
            conn.executemany(
                "insert into chunks values (:id, :doc, :title, :vehicle, :section, :type, :body)",
                chunks,
            )
            conn.executemany(
                "insert into chunks_fts (id, text) values (?, ?)",
                [
                    (c["id"], f"{c['title']}\n{c['section']}\n{c['body']}")
                    for c in chunks
                ],
            )
    finally:
        conn.close()
    return dict(Counter(c["type"] for c in chunks))
