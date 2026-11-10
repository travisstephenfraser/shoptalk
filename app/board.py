"""The shop board: posts, answers, votes, one lead approval per post, and Docs-only notes.

Board text is metadata-only for everything outside this module: `identical` and `related` return
pointers (ids and scope), never question or answer text, and nothing here feeds retrieval or Ask.
No vendor or network call happens here; every write is one transaction.

A post is a question or a tip. A tip is a worker's own knowledge: its text is stored in the post's
`question` column, with one answer by the author carrying the same text, so the vote, lead approval
and Docs-note path work unchanged. Tips are never an Ask pointer.
"""

import re
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import get_args

from app.retrieve import ALIASES, terms
from app.schemas import Severity

SEVERITIES = get_args(Severity)
STATUSES = ("open", "answered", "approved")
OSHA_DOC = "osha-brake-clutch-asbestos"

SCHEMA = """
create table if not exists posts (
    id integer primary key autoincrement,
    author_id text not null, author_name text not null,
    question text not null, question_norm text not null,
    severity text not null, severity_classified integer not null,
    vehicle text, job text, system text,
    idempotency_key text not null, created_at text not null,
    kind text not null default 'question',
    unique (author_id, idempotency_key)
);
create table if not exists answers (
    id integer primary key autoincrement,
    post_id integer not null references posts(id),
    author_id text not null, author_name text not null,
    text text not null, created_at text not null
);
create table if not exists votes (
    answer_id integer not null references answers(id),
    voter_id text not null,
    primary key (answer_id, voter_id)
);
create table if not exists approvals (
    post_id integer primary key references posts(id),
    answer_id integer not null references answers(id),
    lead_id text not null, lead_name text not null, approved_at text not null
);
create table if not exists notes (
    note_id integer primary key autoincrement,
    post_id integer not null, answer_id integer not null, target_doc text not null,
    text text not null,
    author_id text not null, author_name text not null,
    approver_id text not null, approver_name text not null, approved_at text not null,
    publisher_id text not null, publisher_name text not null, published_at text not null,
    unique (answer_id, target_doc)
);
"""


class DraftConflict(ValueError):
    """This author's draft key already names a different draft (kind, text or scope)."""


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def normalise(question: str) -> str:
    """Lower-case and collapse whitespace; punctuation, numbers, units, negation and sides stay."""
    return " ".join(question.lower().split())


def same_draft(existing, kind, text, vehicle, job, system) -> bool:
    """Whether a stored post (a row or a post dict) is this draft: kind, normalised text, scope."""
    return (
        existing["kind"] == kind
        and normalise(existing["question"]) == normalise(text)
        and (existing["vehicle"], existing["job"], existing["system"]) == (vehicle, job, system)
    )


def _groups(question):
    """Each distinct original content term with the words it stands for (itself plus aliases)."""
    out = {}
    for word in re.findall(r"[a-z0-9]+", question.lower()):
        if word in set(terms(word)):
            out[word] = {word, *ALIASES.get(word, ())}
    return out


def status_of(answer_count, approved):
    """The one place a post's status is decided."""
    return "approved" if approved else ("answered" if answer_count else "open")


def _person(emp):
    return {"id": emp.id, "name": emp.name}


def _require_lead(emp):
    if getattr(emp, "role", None) != "lead":
        raise PermissionError("only a lead may do this")


class SqliteBoardStore:
    def __init__(self, path):
        self.path = Path(path)
        with closing(self._connect()) as conn, conn:
            conn.executescript(SCHEMA)
        # A board from before tips has no `kind` column. Check and add it under one write lock so
        # two stores opening the same old file cannot both try the ALTER.
        with self._write() as conn:
            columns = {r["name"] for r in conn.execute("pragma table_info(posts)")}
            if "kind" not in columns:
                conn.execute(
                    "alter table posts add column kind text not null default 'question'"
                )

    def _connect(self):
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("pragma foreign_keys = on")
        return conn

    @contextmanager
    def _write(self):
        """One connection, one write lock held from the checks to the writes, one commit."""
        conn = self._connect()
        conn.isolation_level = None
        try:
            conn.execute("begin immediate")
            try:
                yield conn
            except BaseException:
                conn.execute("rollback")
                raise
            conn.execute("commit")
        finally:
            conn.close()

    # posts -------------------------------------------------------------------------------
    @staticmethod
    def _post(row, conn):
        count = conn.execute(
            "select count(*) from answers where post_id = ?", (row["id"],)
        ).fetchone()[0]
        approved = conn.execute(
            "select 1 from approvals where post_id = ?", (row["id"],)
        ).fetchone()
        latest = conn.execute(
            "select max(created_at) from answers where post_id = ?", (row["id"],)
        ).fetchone()[0]
        # The newest answer by someone other than the post's author (a tip's own answer is not a
        # reply), or None.
        latest_reply = conn.execute(
            "select max(created_at) from answers where post_id = ? and author_id != ?",
            (row["id"], row["author_id"]),
        ).fetchone()[0]
        return {
            "id": row["id"],
            "kind": row["kind"],
            "author": {"id": row["author_id"], "name": row["author_name"]},
            "question": row["question"],
            "severity": row["severity"],
            "severity_classified": bool(row["severity_classified"]),
            "vehicle": row["vehicle"],
            "job": row["job"],
            "system": row["system"],
            "created_at": row["created_at"],
            "answer_count": count,
            "latest_answer_at": latest,
            "latest_reply_at": latest_reply,
            "approved": approved is not None,
            "status": status_of(count, approved is not None),
        }

    def create_post(self, author, question, severity, severity_classified, vehicle, job,
                    system, idempotency_key):
        if severity not in SEVERITIES:
            raise ValueError("unknown severity")
        if not question or not question.strip():
            raise ValueError("question is empty")
        with self._write() as conn:
            row, _ = self._claim(conn, "question", author, question, severity,
                                 severity_classified, vehicle, job, system, idempotency_key)
            return self._post(row, conn)

    def create_tip(self, author, text, vehicle, job, system, idempotency_key):
        """A tip: no severity call, so stored high and unclassified, with the author's own answer.

        The post and its answer are one transaction; a repeat of the same draft adds nothing."""
        if not text or not text.strip():
            raise ValueError("tip is empty")
        with self._write() as conn:
            row, new = self._claim(conn, "tip", author, text, "high", False,
                                   vehicle, job, system, idempotency_key)
            if new:
                conn.execute(
                    "insert into answers (post_id, author_id, author_name, text, created_at)"
                    " values (?,?,?,?,?)",
                    (row["id"], author.id, author.name, text, row["created_at"]),
                )
            return self._post(row, conn)

    @staticmethod
    def _claim(conn, kind, author, text, severity, classified, vehicle, job, system, key):
        """Under the caller's write lock: this author's row for the key, or a new one.

        Raises DraftConflict when the key already names another draft; returns (row, inserted)."""
        found = "select * from posts where author_id = ? and idempotency_key = ?"
        row = conn.execute(found, (author.id, key)).fetchone()
        if row is not None:
            if not same_draft(row, kind, text, vehicle, job, system):
                raise DraftConflict("this draft key was used for another draft")
            return row, False
        conn.execute(
            "insert into posts (author_id, author_name, question, question_norm, severity,"
            " severity_classified, vehicle, job, system, idempotency_key, created_at, kind)"
            " values (?,?,?,?,?,?,?,?,?,?,?,?)",
            (author.id, author.name, text, normalise(text), severity, int(bool(classified)),
             vehicle, job, system, key, _now(), kind),
        )
        return conn.execute(found, (author.id, key)).fetchone(), True

    def post_for_key(self, author_id, idempotency_key):
        """The post this author already made under this key, or None (read before any paid call)."""
        with closing(self._connect()) as conn:
            row = conn.execute(
                "select * from posts where author_id = ? and idempotency_key = ?",
                (author_id, idempotency_key),
            ).fetchone()
            return self._post(row, conn) if row else None

    def list_posts(self, *, status=None, author_id=None, vehicle=None, system=None):
        if status is not None and status not in STATUSES:
            raise ValueError("status is open, answered or approved")
        where, args = [], []
        for col, val in (("author_id", author_id), ("vehicle", vehicle), ("system", system)):
            if val is not None:
                where.append(f"{col} = ?")
                args.append(val)
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "select * from posts"
                + (" where " + " and ".join(where) if where else "")
                + " order by id desc",
                args,
            ).fetchall()
            posts = [self._post(r, conn) for r in rows]
        if status is not None:
            posts = [p for p in posts if p["status"] == status]
        return posts

    def get_post(self, post_id):
        with closing(self._connect()) as conn:
            row = conn.execute("select * from posts where id = ?", (post_id,)).fetchone()
            if row is None:
                raise KeyError(post_id)
            post = self._post(row, conn)
            approval = conn.execute(
                "select * from approvals where post_id = ?", (post_id,)
            ).fetchone()
            approved_id = approval["answer_id"] if approval else None
            rows = conn.execute(
                "select a.*, (select count(*) from votes v where v.answer_id = a.id) as votes"
                " from answers a where a.post_id = ?"
                " order by (a.id = ?) desc, votes desc, a.created_at asc, a.id asc",
                (post_id, approved_id if approved_id is not None else -1),
            ).fetchall()
            notes = conn.execute(
                "select * from notes where post_id = ? order by note_id", (post_id,)
            ).fetchall()
        post["notes"] = [self._note(r) for r in notes]
        post["answers"] = [
            {
                "id": r["id"],
                "author": {"id": r["author_id"], "name": r["author_name"]},
                "text": r["text"],
                "votes": r["votes"],
                "approved": r["id"] == approved_id,
                "created_at": r["created_at"],
            }
            for r in rows
        ]
        post["approval"] = (
            {"lead": {"id": approval["lead_id"], "name": approval["lead_name"]},
             "approved_at": approval["approved_at"], "answer_id": approved_id}
            if approval else None
        )
        return post

    # answers, votes, approval ------------------------------------------------------------
    def add_answer(self, post_id, author, text):
        if not text or not text.strip():
            raise ValueError("answer is empty")
        with closing(self._connect()) as conn, conn:
            if conn.execute("select 1 from posts where id = ?", (post_id,)).fetchone() is None:
                raise KeyError(post_id)
            cur = conn.execute(
                "insert into answers (post_id, author_id, author_name, text, created_at)"
                " values (?,?,?,?,?)",
                (post_id, author.id, author.name, text, _now()),
            )
            return {"id": cur.lastrowid, "post_id": post_id, "author": _person(author),
                    "text": text}

    def vote(self, answer_id, voter):
        with closing(self._connect()) as conn, conn:
            if conn.execute("select 1 from answers where id = ?", (answer_id,)).fetchone() is None:
                raise KeyError(answer_id)
            conn.execute(
                "insert or ignore into votes (answer_id, voter_id) values (?,?)",
                (answer_id, voter.id),
            )
            return conn.execute(
                "select count(*) from votes where answer_id = ?", (answer_id,)
            ).fetchone()[0]

    def approve(self, answer_id, lead):
        _require_lead(lead)
        with self._write() as conn:
            row = conn.execute("select post_id from answers where id = ?", (answer_id,)).fetchone()
            if row is None:
                raise KeyError(answer_id)
            at = _now()
            conn.execute(
                "insert or replace into approvals (post_id, answer_id, lead_id, lead_name,"
                " approved_at) values (?,?,?,?,?)",
                (row["post_id"], answer_id, lead.id, lead.name, at),
            )
            return {"post_id": row["post_id"], "answer_id": answer_id,
                    "approver": _person(lead), "approved_at": at}

    # notes -------------------------------------------------------------------------------
    def add_note(self, answer_id, lead, target_doc, confirmed_scope, docs):
        _require_lead(lead)
        doc = docs.get(target_doc) if isinstance(docs, dict) else None
        if doc is None:
            raise ValueError("target document does not exist")
        if target_doc == OSHA_DOC or not doc.get("synthetic"):
            raise ValueError("notes go only on the shop's own synthetic documents")
        scope = confirmed_scope or {}
        with self._write() as conn:
            ans = conn.execute("select * from answers where id = ?", (answer_id,)).fetchone()
            if ans is None:
                raise KeyError(answer_id)
            post = conn.execute("select * from posts where id = ?", (ans["post_id"],)).fetchone()
            appr = conn.execute(
                "select * from approvals where post_id = ? and answer_id = ?",
                (post["id"], answer_id),
            ).fetchone()
            if appr is None:
                raise ValueError("only the approved answer can become a note")
            # The lead's confirmed scope must name the target's vehicle and system, and agree
            # with whatever scope the post already carries.
            for key in ("vehicle", "system"):
                want = (doc.get(key) or "").lower()
                if (scope.get(key) or "").lower() != want:
                    raise ValueError(f"confirmed {key} does not match the target document")
                if post[key] is not None and post[key].lower() != want:
                    raise ValueError(f"the post's {key} does not match the target document")
            if post["job"] is not None:
                if target_doc != post["job"] or scope.get("job") != post["job"]:
                    raise ValueError("a post with a job may only be noted on that job's document")
            elif scope.get("job") not in (None, target_doc):
                raise ValueError("confirmed job does not match the target document")
            existing = conn.execute(
                "select * from notes where answer_id = ? and target_doc = ?",
                (answer_id, target_doc),
            ).fetchone()
            if existing is not None:
                return self._note(existing)
            at = _now()
            cur = conn.execute(
                "insert into notes (post_id, answer_id, target_doc, text, author_id, author_name,"
                " approver_id, approver_name, approved_at, publisher_id, publisher_name,"
                " published_at) values (?,?,?,?,?,?,?,?,?,?,?,?)",
                (post["id"], answer_id, target_doc, ans["text"], ans["author_id"],
                 ans["author_name"], appr["lead_id"], appr["lead_name"], appr["approved_at"],
                 lead.id, lead.name, at),
            )
            return {
                "note_id": cur.lastrowid,
                "post_id": post["id"],
                "answer_id": answer_id,
                "target_doc": target_doc,
                "text": ans["text"],
                "author": {"id": ans["author_id"], "name": ans["author_name"]},
                "approver": {"id": appr["lead_id"], "name": appr["lead_name"]},
                "publisher": _person(lead),
                "published_at": at,
                "simulated": True,
            }

    def remove_note(self, note_id, lead):
        _require_lead(lead)
        with closing(self._connect()) as conn, conn:
            if conn.execute("delete from notes where note_id = ?", (note_id,)).rowcount == 0:
                raise KeyError(note_id)

    def notes_for(self, doc):
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "select * from notes where target_doc = ? order by note_id", (doc,)
            ).fetchall()
        return [self._note(r) for r in rows]

    @staticmethod
    def _note(r):
        return {
            "note_id": r["note_id"],
            "post_id": r["post_id"],
            "answer_id": r["answer_id"],
            "target_doc": r["target_doc"],
            "text": r["text"],
            "author": {"id": r["author_id"], "name": r["author_name"]},
            "approver": {"id": r["approver_id"], "name": r["approver_name"]},
            "publisher": {"id": r["publisher_id"], "name": r["publisher_name"]},
            "published_at": r["published_at"],
            "simulated": True,
        }

    # pointers (metadata only) --------------------------------------------------------------
    def _pointer(self, conn, row):
        post = self._post(row, conn)
        return {k: post[k] for k in ("id", "vehicle", "job", "system", "severity",
                                      "answer_count", "approved", "status", "created_at")}

    def identical(self, question, vehicle, job, system):
        with closing(self._connect()) as conn:
            row = conn.execute(
                "select * from posts where kind = 'question' and question_norm = ?"
                " and vehicle is ? and job is ? and system is ? order by id desc limit 1",
                (normalise(question), vehicle, job, system),
            ).fetchone()
            return self._pointer(conn, row) if row else None

    def related(self, question, vehicle):
        mine = _groups(question)
        if not mine:
            return None
        with closing(self._connect()) as conn:
            best, best_n = None, 1
            for row in conn.execute(
                "select * from posts where kind = 'question' and vehicle is ?"
                " order by id desc",
                (vehicle,),
            ):
                theirs = set(terms(row["question"]))
                n = sum(1 for group in mine.values() if group & theirs)
                if n > best_n:  # strict: on a tie the newer post, seen first, stays
                    best, best_n = row, n
            return self._pointer(conn, best) if best else None
