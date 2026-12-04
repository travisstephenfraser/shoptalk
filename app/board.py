"""The shop board: posts, answers, votes, one lead approval per post, and Docs-only notes.

Board text is metadata-only for everything outside this module: `identical` and `related` return
pointers (ids and scope), never question or answer text, and nothing here feeds retrieval or Ask.
No vendor or network call happens here; every write is one transaction.

Every write is logged in `activity` for the person who made it, and `undo` reverts one logged
change by recording another (a withdrawn post or answer, a rejected answer, an approval taken back,
a note removed or brought back): history is only ever added to. Each change to a document's notes
saves the document's whole note list as a version in `doc_versions`, which a lead may restore.

A post is a question or a tip. A tip is a worker's own knowledge: its text is stored in the post's
`question` column, with one answer by the author carrying the same text, so the vote, lead approval
and Docs-note path work unchanged. Tips are never an Ask pointer.
"""

import json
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
create table if not exists activity (
    id integer primary key autoincrement,
    actor_id text not null, actor_name text not null,
    kind text not null,
    post_id integer, answer_id integer, note_id integer, doc text,
    detail text not null default '{}',
    created_at text not null,
    undone_at text, undo_of integer
);
create table if not exists doc_versions (
    id integer primary key autoincrement,
    doc text not null,
    notes text not null,
    actor_id text not null, actor_name text not null,
    change text not null, restored_from integer,
    created_at text not null
);
"""

# Columns added after the first boards shipped: (table, column, declaration).
ADDED_COLUMNS = (
    ("posts", "kind", "text not null default 'question'"),
    ("posts", "withdrawn_at", "text"),
    ("answers", "withdrawn_at", "text"),
    ("answers", "rejected_at", "text"),
    ("answers", "rejected_by_id", "text"),
    ("answers", "rejected_by_name", "text"),
    ("answers", "edited_by_id", "text"),
    ("answers", "edited_by_name", "text"),
    ("answers", "edited_at", "text"),
    ("notes", "edited_by_id", "text"),
    ("notes", "edited_by_name", "text"),
)
# An answer that counts: not withdrawn by its author and not rejected by a lead.
ACTIVE = "withdrawn_at is null and rejected_at is null"
NOTE_COLUMNS = ("note_id", "post_id", "answer_id", "target_doc", "text", "author_id",
                "author_name", "approver_id", "approver_name", "approved_at", "publisher_id",
                "publisher_name", "published_at", "edited_by_id", "edited_by_name")
# Why an activity entry can no longer be undone.
BLOCKED = ("undone", "undo", "answered", "approved", "rejected", "changed")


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


def _edited_by(r):
    """Who edited the text as they approved it, or None. Rows and snapshots saved before the
    marker existed have no such keys."""
    keys = r.keys()
    if "edited_by_id" not in keys or r["edited_by_id"] is None:
        return None
    return {"id": r["edited_by_id"], "name": r["edited_by_name"]}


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
        # An older board lacks some columns. Check and add them under one write lock so two
        # stores opening the same old file cannot both try the ALTER.
        with self._write() as conn:
            for table, column, declaration in ADDED_COLUMNS:
                columns = {r["name"] for r in conn.execute(f"pragma table_info({table})")}
                if column not in columns:
                    conn.execute(f"alter table {table} add column {column} {declaration}")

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
            f"select count(*) from answers where post_id = ? and {ACTIVE}", (row["id"],)
        ).fetchone()[0]
        approved = conn.execute(
            "select 1 from approvals where post_id = ?", (row["id"],)
        ).fetchone()
        latest = conn.execute(
            f"select max(created_at) from answers where post_id = ? and {ACTIVE}", (row["id"],)
        ).fetchone()[0]
        # The newest answer by someone other than the post's author (a tip's own answer is not a
        # reply), or None.
        latest_reply = conn.execute(
            f"select max(created_at) from answers where post_id = ? and author_id != ? and {ACTIVE}",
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
            row, new = self._claim(conn, "question", author, question, severity,
                                   severity_classified, vehicle, job, system, idempotency_key)
            if new:
                self._log(conn, author, "question", post_id=row["id"])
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
                self._log(conn, author, "tip", post_id=row["id"])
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
        where, args = ["withdrawn_at is null"], []
        for col, val in (("author_id", author_id), ("vehicle", vehicle), ("system", system)):
            if val is not None:
                where.append(f"{col} = ?")
                args.append(val)
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "select * from posts where " + " and ".join(where) + " order by id desc",
                args,
            ).fetchall()
            posts = [self._post(r, conn) for r in rows]
        if status is not None:
            posts = [p for p in posts if p["status"] == status]
        return posts

    def get_post(self, post_id):
        with closing(self._connect()) as conn:
            row = conn.execute(
                "select * from posts where id = ? and withdrawn_at is null", (post_id,)
            ).fetchone()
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
                " and a.withdrawn_at is null and a.rejected_at is null"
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
                "edited_by": _edited_by(r),
                "edited_at": r["edited_at"],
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
        with self._write() as conn:
            if conn.execute(
                "select 1 from posts where id = ? and withdrawn_at is null", (post_id,)
            ).fetchone() is None:
                raise KeyError(post_id)
            cur = conn.execute(
                "insert into answers (post_id, author_id, author_name, text, created_at)"
                " values (?,?,?,?,?)",
                (post_id, author.id, author.name, text, _now()),
            )
            self._log(conn, author, "answer", post_id=post_id, answer_id=cur.lastrowid)
            return {"id": cur.lastrowid, "post_id": post_id, "author": _person(author),
                    "text": text}

    def vote(self, answer_id, voter):
        with closing(self._connect()) as conn, conn:
            if conn.execute(
                f"select 1 from answers where id = ? and {ACTIVE}", (answer_id,)
            ).fetchone() is None:
                raise KeyError(answer_id)
            conn.execute(
                "insert or ignore into votes (answer_id, voter_id) values (?,?)",
                (answer_id, voter.id),
            )
            return conn.execute(
                "select count(*) from votes where answer_id = ?", (answer_id,)
            ).fetchone()[0]

    def approve(self, answer_id, lead, text=None):
        """Approve one answer for its post. A lead may edit the text as they approve: the answer
        takes the new text and the original is kept in the activity log, so undo can restore it."""
        _require_lead(lead)
        if text is not None and not text.strip():
            raise ValueError("answer is empty")
        with self._write() as conn:
            ans = conn.execute("select * from answers where id = ?", (answer_id,)).fetchone()
            if ans is None:
                raise KeyError(answer_id)
            if ans["withdrawn_at"] is not None or ans["rejected_at"] is not None:
                raise ValueError("a withdrawn or rejected answer cannot be approved")
            self._require_open_post(conn, ans["post_id"])
            prev = conn.execute(
                "select * from approvals where post_id = ?", (ans["post_id"],)
            ).fetchone()
            edited = text is not None and text != ans["text"]
            at = _now()
            if edited:
                conn.execute(
                    "update answers set text = ?, edited_by_id = ?, edited_by_name = ?,"
                    " edited_at = ? where id = ?",
                    (text, lead.id, lead.name, at, answer_id),
                )
            conn.execute(
                "insert or replace into approvals (post_id, answer_id, lead_id, lead_name,"
                " approved_at) values (?,?,?,?,?)",
                (ans["post_id"], answer_id, lead.id, lead.name, at),
            )
            self._log(conn, lead, "approve", post_id=ans["post_id"], answer_id=answer_id,
                      detail={"approved_at": at, "edited": edited,
                              "original_text": ans["text"] if edited else None,
                              "original_edit": ({k: ans[k] for k in
                                                 ("edited_by_id", "edited_by_name", "edited_at")}
                                                if edited else None),
                              "prev": dict(prev) if prev else None})
            return {"post_id": ans["post_id"], "answer_id": answer_id,
                    "approver": _person(lead), "approved_at": at}

    def reject(self, answer_id, lead):
        """A lead sends an answer back: it drops out of the thread and the post reopens."""
        _require_lead(lead)
        with self._write() as conn:
            ans = conn.execute("select * from answers where id = ?", (answer_id,)).fetchone()
            if ans is None:
                raise KeyError(answer_id)
            if ans["withdrawn_at"] is not None or ans["rejected_at"] is not None:
                raise ValueError("this answer is already withdrawn or rejected")
            self._require_open_post(conn, ans["post_id"])
            if conn.execute(
                "select 1 from approvals where answer_id = ?", (answer_id,)
            ).fetchone():
                raise ValueError("the approved answer cannot be rejected; undo the approval")
            at = _now()
            conn.execute(
                "update answers set rejected_at = ?, rejected_by_id = ?, rejected_by_name = ?"
                " where id = ?",
                (at, lead.id, lead.name, answer_id),
            )
            self._log(conn, lead, "reject", post_id=ans["post_id"], answer_id=answer_id)
            return {"post_id": ans["post_id"], "answer_id": answer_id, "rejected_at": at}

    @staticmethod
    def _require_open_post(conn, post_id):
        """The post, unless its author took it back: nothing may be approved, rejected or noted
        on a withdrawn question."""
        post = conn.execute("select * from posts where id = ?", (post_id,)).fetchone()
        if post is None or post["withdrawn_at"] is not None:
            raise ValueError("this question was withdrawn")
        return post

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
            post = self._require_open_post(conn, ans["post_id"])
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
                " published_at, edited_by_id, edited_by_name)"
                " values (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (post["id"], answer_id, target_doc, ans["text"], ans["author_id"],
                 ans["author_name"], appr["lead_id"], appr["lead_name"], appr["approved_at"],
                 lead.id, lead.name, at, ans["edited_by_id"], ans["edited_by_name"]),
            )
            self._snapshot(conn, target_doc, lead, "note_added")
            self._log(conn, lead, "note_added", post_id=post["id"], answer_id=answer_id,
                      note_id=cur.lastrowid, doc=target_doc)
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
                "edited_by": _edited_by(ans),
                "simulated": True,
            }

    def remove_note(self, note_id, lead):
        _require_lead(lead)
        with self._write() as conn:
            row = conn.execute("select * from notes where note_id = ?", (note_id,)).fetchone()
            if row is None:
                raise KeyError(note_id)
            conn.execute("delete from notes where note_id = ?", (note_id,))
            self._snapshot(conn, row["target_doc"], lead, "note_removed")
            self._log(conn, lead, "note_removed", post_id=row["post_id"],
                      answer_id=row["answer_id"], note_id=note_id, doc=row["target_doc"],
                      detail={"note": dict(row)})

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
            "edited_by": _edited_by(r),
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
                " and vehicle is ? and job is ? and system is ? and withdrawn_at is null"
                " order by id desc limit 1",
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
                " and withdrawn_at is null order by id desc",
                (vehicle,),
            ):
                theirs = set(terms(row["question"]))
                n = sum(1 for group in mine.values() if group & theirs)
                if n > best_n:  # strict: on a tie the newer post, seen first, stays
                    best, best_n = row, n
            return self._pointer(conn, best) if best else None

    # activity and undo --------------------------------------------------------------------
    @staticmethod
    def _log(conn, actor, kind, post_id=None, answer_id=None, note_id=None, doc=None,
             detail=None, undo_of=None):
        cur = conn.execute(
            "insert into activity (actor_id, actor_name, kind, post_id, answer_id, note_id, doc,"
            " detail, created_at, undo_of) values (?,?,?,?,?,?,?,?,?,?)",
            (actor.id, actor.name, kind, post_id, answer_id, note_id, doc,
             json.dumps(detail or {}), _now(), undo_of),
        )
        return cur.lastrowid

    @staticmethod
    def _blocked(conn, e):
        """Why this entry can't be undone now (one of BLOCKED), or None."""
        if e["kind"] == "undo":
            return "undo"
        if e["undone_at"] is not None:
            return "undone"
        detail = json.loads(e["detail"])
        approval = (
            conn.execute("select * from approvals where post_id = ?", (e["post_id"],)).fetchone()
            if e["post_id"] is not None else None
        )
        kind = e["kind"]
        if kind in ("question", "tip"):
            if approval is not None:
                return "approved"
            if kind == "question" and conn.execute(
                f"select 1 from answers where post_id = ? and author_id != ? and {ACTIVE}",
                (e["post_id"], e["actor_id"]),
            ).fetchone():
                return "answered"
            return None
        if kind == "answer":
            ans = conn.execute("select * from answers where id = ?", (e["answer_id"],)).fetchone()
            if approval is not None and approval["answer_id"] == e["answer_id"]:
                return "approved"
            return "rejected" if ans["rejected_at"] is not None else None
        if kind == "approve":
            current = (approval is not None and approval["answer_id"] == e["answer_id"]
                       and approval["approved_at"] == detail.get("approved_at"))
            return None if current else "changed"
        if kind == "reject":
            ans = conn.execute("select * from answers where id = ?", (e["answer_id"],)).fetchone()
            return None if ans["rejected_at"] is not None else "changed"
        if kind == "note_added":
            found = conn.execute(
                "select 1 from notes where note_id = ?", (e["note_id"],)
            ).fetchone()
            return None if found else "changed"
        if kind == "note_removed":
            found = conn.execute(
                "select 1 from notes where note_id = ? or (answer_id = ? and target_doc = ?)",
                (e["note_id"], e["answer_id"], e["doc"]),
            ).fetchone()
            return "changed" if found or not SqliteBoardStore._backed(conn, detail["note"]) else None
        if kind == "restore":
            latest = conn.execute(
                "select max(id) from doc_versions where doc = ?", (e["doc"],)
            ).fetchone()[0]
            return None if latest == detail.get("version_id") else "changed"
        return "changed"

    def _entry(self, conn, e):
        detail = json.loads(e["detail"])
        post = (conn.execute("select * from posts where id = ?", (e["post_id"],))
                .fetchone() if e["post_id"] is not None else None)
        status = (self._post(post, conn)["status"]
                  if post is not None and post["withdrawn_at"] is None else None)
        ans = (conn.execute("select text from answers where id = ?", (e["answer_id"],))
               .fetchone() if e["answer_id"] is not None else None)
        text = ans["text"] if ans else None
        if e["kind"] == "note_removed" and detail.get("note"):
            text = detail["note"]["text"]
        blocked = self._blocked(conn, e)
        return {
            "id": e["id"],
            "kind": e["kind"],
            "created_at": e["created_at"],
            "post_id": e["post_id"],
            "answer_id": e["answer_id"],
            "note_id": e["note_id"],
            "doc": e["doc"],
            "question": post["question"] if post else None,
            "status": status,
            "text": text,
            "edited": bool(detail.get("edited")),
            "undone": e["undone_at"] is not None,
            "undo_of": e["undo_of"],
            "undoable": blocked is None,
            "blocked": blocked,
        }

    def activity(self, actor_id):
        """This person's activity, newest first, each with whether it can still be undone."""
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "select * from activity where actor_id = ? order by id desc", (actor_id,)
            ).fetchall()
            return [self._entry(conn, r) for r in rows]

    def undo(self, entry_id, actor):
        """Revert one of this person's own logged changes, and log the undo."""
        with self._write() as conn:
            e = conn.execute("select * from activity where id = ?", (entry_id,)).fetchone()
            if e is None:
                raise KeyError(entry_id)
            if e["actor_id"] != actor.id:
                raise PermissionError("only the person who made a change may undo it")
            if self._blocked(conn, e) is not None:
                raise ValueError("this change can no longer be undone")
            detail = json.loads(e["detail"])
            now = _now()
            kind = e["kind"]
            if kind in ("question", "tip"):
                conn.execute("update posts set withdrawn_at = ? where id = ?", (now, e["post_id"]))
            elif kind == "answer":
                conn.execute(
                    "update answers set withdrawn_at = ? where id = ?", (now, e["answer_id"])
                )
            elif kind == "approve":
                if detail.get("edited"):
                    was = detail.get("original_edit") or {}
                    conn.execute(
                        "update answers set text = ?, edited_by_id = ?, edited_by_name = ?,"
                        " edited_at = ? where id = ?",
                        (detail["original_text"], was.get("edited_by_id"),
                         was.get("edited_by_name"), was.get("edited_at"), e["answer_id"]),
                    )
                for note in conn.execute(
                    "select * from notes where answer_id = ?", (e["answer_id"],)
                ).fetchall():
                    conn.execute("delete from notes where note_id = ?", (note["note_id"],))
                    self._snapshot(conn, note["target_doc"], actor, "note_removed")
                prev = detail.get("prev")
                if prev:
                    conn.execute(
                        "insert or replace into approvals (post_id, answer_id, lead_id,"
                        " lead_name, approved_at) values (?,?,?,?,?)",
                        (prev["post_id"], prev["answer_id"], prev["lead_id"], prev["lead_name"],
                         prev["approved_at"]),
                    )
                else:
                    conn.execute("delete from approvals where post_id = ?", (e["post_id"],))
            elif kind == "reject":
                conn.execute(
                    "update answers set rejected_at = null, rejected_by_id = null,"
                    " rejected_by_name = null where id = ?",
                    (e["answer_id"],),
                )
            elif kind == "note_added":
                conn.execute("delete from notes where note_id = ?", (e["note_id"],))
                self._snapshot(conn, e["doc"], actor, "note_removed")
            elif kind == "note_removed":
                self._insert_note(conn, detail["note"])
                self._snapshot(conn, e["doc"], actor, "note_added")
            elif kind == "restore":
                self._apply_version(conn, e["doc"], detail["prev_version_id"])
                self._snapshot(conn, e["doc"], actor, "restored",
                               restored_from=detail["prev_version_id"])
            conn.execute("update activity set undone_at = ? where id = ?", (now, entry_id))
            new_id = self._log(conn, actor, "undo", post_id=e["post_id"],
                               answer_id=e["answer_id"], note_id=e["note_id"], doc=e["doc"],
                               undo_of=entry_id)
            row = conn.execute("select * from activity where id = ?", (new_id,)).fetchone()
            return self._entry(conn, row)

    # Docs note versions --------------------------------------------------------------------
    @staticmethod
    def _backed(conn, note):
        """Whether a note may stand in Docs now: its answer is still the post's approved one,
        still active, with the text the note carries, on a question that wasn't withdrawn. Undo
        and restore bring a note back only if this holds, so a note never outlives its approval."""
        return conn.execute(
            "select 1 from approvals ap join answers a on a.id = ap.answer_id"
            " join posts p on p.id = ap.post_id"
            " where ap.post_id = ? and ap.answer_id = ? and a.text = ?"
            " and a.withdrawn_at is null and a.rejected_at is null and p.withdrawn_at is null",
            (note["post_id"], note["answer_id"], note["text"]),
        ).fetchone() is not None

    @staticmethod
    def _insert_note(conn, note):
        conn.execute(
            f"insert into notes ({', '.join(NOTE_COLUMNS)})"
            f" values ({', '.join('?' for _ in NOTE_COLUMNS)})",
            tuple(note.get(c) for c in NOTE_COLUMNS),
        )

    def _apply_version(self, conn, doc, version_id):
        row = conn.execute(
            "select notes from doc_versions where id = ? and doc = ?", (version_id, doc)
        ).fetchone()
        if row is None:
            raise KeyError(version_id)
        conn.execute("delete from notes where target_doc = ?", (doc,))
        # A note whose approval is gone stays out: restoring a version never re-publishes it.
        for note in json.loads(row["notes"]):
            if self._backed(conn, note):
                self._insert_note(conn, note)

    @staticmethod
    def _snapshot(conn, doc, actor, change, restored_from=None):
        """Save the document's whole note list, after a change, as a new version."""
        rows = conn.execute(
            "select * from notes where target_doc = ? order by note_id", (doc,)
        ).fetchall()
        cur = conn.execute(
            "insert into doc_versions (doc, notes, actor_id, actor_name, change, restored_from,"
            " created_at) values (?,?,?,?,?,?,?)",
            (doc, json.dumps([dict(r) for r in rows]), actor.id, actor.name, change,
             restored_from, _now()),
        )
        return cur.lastrowid

    def _version(self, r):
        return {
            "id": r["id"],
            "doc": r["doc"],
            "created_at": r["created_at"],
            "actor": {"id": r["actor_id"], "name": r["actor_name"]},
            "change": r["change"],
            "restored_from": r["restored_from"],
            "notes": [self._note(n) for n in json.loads(r["notes"])],
        }

    def doc_history(self, doc):
        """Every saved version of a document's notes, newest first."""
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "select * from doc_versions where doc = ? order by id desc", (doc,)
            ).fetchall()
        return [self._version(r) for r in rows]

    def restore(self, doc, version_id, lead):
        """A lead brings back an older version of a document's notes, as a new version."""
        _require_lead(lead)
        with self._write() as conn:
            found = conn.execute(
                "select 1 from doc_versions where id = ? and doc = ?", (version_id, doc)
            ).fetchone()
            if found is None:
                raise KeyError(version_id)
            latest = conn.execute(
                "select max(id) from doc_versions where doc = ?", (doc,)
            ).fetchone()[0]
            if version_id == latest:
                raise ValueError("that version is already the current one")
            self._apply_version(conn, doc, version_id)
            new_id = self._snapshot(conn, doc, lead, "restored", restored_from=version_id)
            self._log(conn, lead, "restore", doc=doc,
                      detail={"prev_version_id": latest, "version_id": new_id,
                              "restored_from": version_id})
            row = conn.execute("select * from doc_versions where id = ?", (new_id,)).fetchone()
            return self._version(row)
