"""The shop's documents as chunks in SQLite, with a full-text index over title, heading and body.

One markdown file is one document. Its front matter names the title and the vehicle; each
`## [type] Heading` starts one chunk. Anything before the first heading is not a chunk.
"""

import hashlib
import json
import re
import sqlite3
from collections import Counter
from pathlib import Path

# Bump whenever parse_doc or the index schema/tokenizer changes semantics.
INDEX_VERSION = "parser-1/schema-2"

SYNTHETIC_MARKER = "SYNTHETIC TEST DOCUMENT"
SYSTEMS_VERSION = "systems-v1"
SYSTEMS = ("Brakes", "Fluids & filters", "Electrical", "Shop safety")
NO_SYSTEMS_DIGEST = "no-systems-map"
TYPES = ("train", "task", "step", "hazard")
HEADING = re.compile(r"^## (.*)$")
TYPED = re.compile(r"^\[([a-z]+)\]\s+(\S.*)$")

SCHEMA = """
drop table if exists chunks;
drop table if exists chunks_fts;
create table chunks (
    id text primary key, doc text not null, title text not null, vehicle text not null,
    section text not null, type text not null, body text not null,
    system text not null default '', synthetic integer not null default 0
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
    preamble: list[str] = []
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
        else:
            preamble.append(line)
    # The marker counts only where a reader meets it first, outside every chunk body.
    synthetic = SYNTHETIC_MARKER in "\n".join(preamble)
    for chunk in chunks:
        chunk["body"] = "\n".join(chunk["body"]).strip()
        chunk["synthetic"] = synthetic
    return chunks


def read_corpus(corpus_dir):
    """Every chunk of every .md file directly inside `corpus_dir`, in file-name order."""
    return [
        c
        for path in sorted(Path(corpus_dir).glob("*.md"))
        for c in parse_doc(path.read_text(encoding="utf-8"), path.stem)
    ]


def corpus_digest(corpus_dir):
    """Length-framed digest of every .md file's name and bytes, in file-name order."""
    digest = hashlib.sha256()
    for path in sorted(Path(corpus_dir).glob("*.md")):
        name, data = path.name.encode(), path.read_bytes()
        for part in (name, data):
            digest.update(len(part).to_bytes(8, "big") + part)
    return digest.hexdigest()


def _no_duplicates(pairs):
    keys = [k for k, _ in pairs]
    dupes = sorted({k for k in keys if keys.count(k) > 1})
    if dupes:
        raise ValueError(f"systems map repeats a key: {', '.join(dupes)}")
    return dict(pairs)


def parse_systems(raw, corpus_dir=None):
    """The stem to system map in `raw` bytes, checked against the corpus stems."""
    if corpus_dir is None:
        corpus_dir = Path(__file__).resolve().parent.parent / "corpus"
    try:
        data = json.loads(raw, object_pairs_hook=_no_duplicates)
    except json.JSONDecodeError as error:
        raise ValueError(f"systems map is not valid JSON: {error}") from error
    if not isinstance(data, dict) or data.get("version") != SYSTEMS_VERSION:
        raise ValueError(f"systems map version must be {SYSTEMS_VERSION!r}")
    systems, documents = data.get("systems"), data.get("documents")
    if not isinstance(systems, list) or not isinstance(documents, dict):
        raise ValueError("systems map needs a systems list and a documents object")
    if systems != list(SYSTEMS):
        raise ValueError(f"systems map must list exactly {', '.join(SYSTEMS)}")
    unknown = sorted({str(v) for v in documents.values() if v not in SYSTEMS})
    if unknown:
        raise ValueError(f"systems map names unknown systems: {', '.join(unknown)}")
    stems = {p.stem for p in Path(corpus_dir).glob("*.md")}
    if missing := sorted(stems - set(documents)):
        raise ValueError(f"systems map is missing documents: {', '.join(missing)}")
    if extra := sorted(set(documents) - stems):
        raise ValueError(f"systems map names documents not in the corpus: {', '.join(extra)}")
    return dict(documents)


def load_systems(path, corpus_dir=None):
    """`parse_systems` for a file; `corpus_dir` defaults to the bundled corpus."""
    return parse_systems(Path(path).read_bytes(), corpus_dir)


def systems_digest(raw=None):
    """Digest of the validated map bytes, or a fixed marker when there is no map."""
    return NO_SYSTEMS_DIGEST if raw is None else hashlib.sha256(raw).hexdigest()


def ingest(corpus_dir, db_path, *, systems=None):
    """Rebuild the database from every .md file in `corpus_dir`. Returns the chunk count for each type.

    With no `systems` map the system column is empty (historical tools and fixtures). With a map,
    every document needs a known system.
    """
    chunks = read_corpus(corpus_dir)
    if systems is not None:
        for doc in sorted({c["doc"] for c in chunks}):
            if systems.get(doc) not in SYSTEMS:
                raise ValueError(f"{doc}: the systems map has no known system for it")
    for c in chunks:
        c["system"] = systems[c["doc"]] if systems is not None else ""
        c["synthetic"] = int(c["synthetic"])
    conn = sqlite3.connect(db_path)
    try:
        with conn:
            conn.executescript(SCHEMA)
            conn.executemany(
                "insert into chunks (id, doc, title, vehicle, section, type, body, system, synthetic)"
                " values (:id, :doc, :title, :vehicle, :section, :type, :body, :system, :synthetic)",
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


def list_documents(conn, *, vehicle=None, system=None):
    """One row per document, sorted by system then title. A vehicle also matches shop-wide documents."""
    where, args = [], []
    if vehicle is not None:
        where.append("(lower(vehicle) = lower(?) or lower(vehicle) = 'all vehicles')")
        args.append(vehicle)
    if system is not None:
        where.append("system = ?")
        args.append(system)
    rows = conn.execute(
        f"""
        select doc, title, vehicle, system, synthetic,
               sum(type = 'step'), sum(type = 'hazard')
        from chunks
        {"where " + " and ".join(where) if where else ""}
        group by doc
        order by system, title, doc
        """,
        args,
    ).fetchall()
    keys = ("doc", "title", "vehicle", "system", "synthetic", "steps", "hazards")
    return [
        {**dict(zip(keys, row)), "synthetic": bool(row[4])} for row in rows
    ]
