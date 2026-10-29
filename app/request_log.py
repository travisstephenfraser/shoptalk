"""One sanitized metadata row per UUID; never persist questions, answers or audio."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path


def record(path: Path, request_id: str, metadata: dict) -> None:
    with closing(sqlite3.connect(path)) as conn, conn:
        conn.execute(
            "create table if not exists requests (request_id text primary key, metadata text not null)"
        )
        conn.execute(
            "insert into requests values (?,?)",
            (request_id, json.dumps(metadata, allow_nan=False)),
        )
