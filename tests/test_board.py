import sqlite3
import tempfile
import threading
import unittest
from contextlib import closing
from pathlib import Path

from app.board import DraftConflict, SqliteBoardStore
from app.roster import Employee

JORDAN = Employee("4417", "Jordan R.", "technician", "Bay 3")
DANA = Employee("5120", "Dana M.", "lead", "Bay 1")
CHRIS = Employee("3301", "Chris P.", "technician", "Bay 2")

DOCS = {
    "brake-fluid-flush": {"doc": "brake-fluid-flush", "title": "Flush", "vehicle": "Tarn sedan",
                          "system": "brakes", "synthetic": True, "steps": 5, "hazards": 1},
    "rear-brake-shoes": {"doc": "rear-brake-shoes", "title": "Shoes", "vehicle": "Larch pickup",
                         "system": "brakes", "synthetic": True, "steps": 5, "hazards": 1},
    "oil-change": {"doc": "oil-change", "title": "Oil", "vehicle": "Tarn sedan",
                   "system": "engine", "synthetic": True, "steps": 5, "hazards": 1},
    "osha-brake-clutch-asbestos": {"doc": "osha-brake-clutch-asbestos", "title": "OSHA",
                                   "vehicle": "all vehicles", "system": "brakes",
                                   "synthetic": False, "steps": 0, "hazards": 0},
}
TARN_BRAKES = {"vehicle": "Tarn sedan", "system": "brakes", "job": None}


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.store = SqliteBoardStore(Path(d.name) / "board.sqlite3")

    def post(self, q="How tight is the caliper bolt?", author=JORDAN, key="k1", vehicle="Tarn sedan",
             job=None, system="brakes", severity="low"):
        return self.store.create_post(author, q, severity, True, vehicle, job, system, key)

    def approved(self, **kw):
        p = self.post(**kw)
        a = self.store.add_answer(p["id"], CHRIS, "Thirty newton metres.")
        self.store.approve(a["id"], DANA)
        return p, a


class LifecycleTests(Base):
    def test_lifecycle(self):
        p = self.post()
        self.assertEqual(p["severity"], "low")
        self.assertTrue(p["severity_classified"])
        a = self.store.add_answer(p["id"], CHRIS, "Thirty.")
        listed = self.store.list_posts()
        self.assertEqual((listed[0]["answer_count"], listed[0]["approved"]), (1, False))
        self.assertEqual(len(self.store.list_posts(status="answered")), 1)
        self.store.approve(a["id"], DANA)
        self.assertEqual(len(self.store.list_posts(status="approved")), 1)
        self.assertEqual(self.store.list_posts(author_id="x"), [])
        self.assertEqual(len(self.store.list_posts(vehicle="Tarn sedan", system="brakes")), 1)
        self.assertTrue(self.store.get_post(p["id"])["answers"][0]["approved"])

    def test_create_post_idempotent(self):
        a = self.post()
        b = self.post()
        self.assertEqual(a["id"], b["id"])
        self.assertEqual(len(self.store.list_posts()), 1)
        self.assertNotEqual(a["id"], self.post(key="k2")["id"])

    def test_idempotency_key_bound_to_author(self):
        a = self.post(author=JORDAN, key="same")
        b = self.post(author=CHRIS, key="same", q="Other question")
        self.assertNotEqual(a["id"], b["id"])
        self.assertEqual(b["question"], "Other question")

    def test_one_approved_answer(self):
        p = self.post()
        a1 = self.store.add_answer(p["id"], CHRIS, "one")
        a2 = self.store.add_answer(p["id"], JORDAN, "two")
        self.store.approve(a1["id"], DANA)
        self.store.approve(a2["id"], DANA)
        answers = self.store.get_post(p["id"])["answers"]
        self.assertEqual([x["approved"] for x in answers], [True, False])
        self.assertEqual(answers[0]["id"], a2["id"])

    def test_technician_cannot_approve_or_note(self):
        p, a = self.approved()
        with self.assertRaises(PermissionError):
            self.store.approve(a["id"], JORDAN)
        with self.assertRaises(PermissionError):
            self.store.add_note(a["id"], JORDAN, "brake-fluid-flush", TARN_BRAKES, DOCS)
        n = self.store.add_note(a["id"], DANA, "brake-fluid-flush", TARN_BRAKES, DOCS)
        with self.assertRaises(PermissionError):
            self.store.remove_note(n["note_id"], JORDAN)

    def test_status_filter_and_field(self):
        o = self.post(key="o")
        an = self.post(key="an")
        ap = self.post(key="ap")
        self.store.add_answer(an["id"], CHRIS, "x")
        a = self.store.add_answer(ap["id"], CHRIS, "y")
        self.store.approve(a["id"], DANA)
        for status, post in (("open", o), ("answered", an), ("approved", ap)):
            got = self.store.list_posts(status=status)
            self.assertEqual([p["id"] for p in got], [post["id"]])
            self.assertEqual(got[0]["status"], status)
        self.assertEqual(o["status"], "open")
        self.assertEqual(len(self.store.list_posts()), 3)
        with self.assertRaises(ValueError):
            self.store.list_posts(status="bogus")
        for text, want in (("a", "open"), ("b", "answered"), ("c", "approved")):
            q = self.post(text + " lift binder shelf", vehicle=None, system=None, key=text)
            if want != "open":
                x = self.store.add_answer(q["id"], CHRIS, "z")
            if want == "approved":
                self.store.approve(x["id"], DANA)
            self.assertEqual(self.store.identical(text + " lift binder shelf", None, None, None)["status"], want)
            self.assertEqual(self.store.related("lift binder shelf " + text, None)["status"], want)

    def test_vote_once(self):
        p = self.post()
        a = self.store.add_answer(p["id"], CHRIS, "x")
        self.assertEqual(self.store.vote(a["id"], JORDAN), 1)
        self.assertEqual(self.store.vote(a["id"], JORDAN), 1)
        self.assertEqual(self.store.vote(a["id"], DANA), 2)

    def test_answer_order(self):
        p = self.post()
        old = self.store.add_answer(p["id"], CHRIS, "old")
        voted = self.store.add_answer(p["id"], CHRIS, "voted")
        appr = self.store.add_answer(p["id"], CHRIS, "approved")
        new = self.store.add_answer(p["id"], CHRIS, "new")
        self.store.vote(voted["id"], JORDAN)
        self.store.approve(appr["id"], DANA)
        order = [x["text"] for x in self.store.get_post(p["id"])["answers"]]
        self.assertEqual(order, ["approved", "voted", "old", "new"])


class NoteTests(Base):
    def test_note_rejects_osha(self):
        p, a = self.approved(vehicle=None)
        scope = {"vehicle": "all vehicles", "system": "brakes", "job": None}
        with self.assertRaises(ValueError):
            self.store.add_note(a["id"], DANA, "osha-brake-clutch-asbestos", scope, DOCS)
        docs = {**DOCS, "x": {**DOCS["oil-change"], "doc": "x", "synthetic": False}}
        with self.assertRaises(ValueError):
            self.store.add_note(a["id"], DANA, "x", TARN_BRAKES, docs)

    def test_note_rejects_other_vehicle(self):
        p, a = self.approved()
        with self.assertRaises(ValueError):
            self.store.add_note(a["id"], DANA, "rear-brake-shoes",
                                {"vehicle": "Larch pickup", "system": "brakes", "job": None}, DOCS)

    def test_note_requires_approved_answer(self):
        p = self.post()
        a = self.store.add_answer(p["id"], CHRIS, "x")
        with self.assertRaises(ValueError):
            self.store.add_note(a["id"], DANA, "brake-fluid-flush", TARN_BRAKES, DOCS)
        b = self.store.add_answer(p["id"], CHRIS, "y")
        self.store.approve(b["id"], DANA)
        with self.assertRaises(ValueError):
            self.store.add_note(a["id"], DANA, "brake-fluid-flush", TARN_BRAKES, DOCS)

    def test_note_snapshot_and_undo(self):
        p, a = self.approved()
        n = self.store.add_note(a["id"], DANA, "brake-fluid-flush", TARN_BRAKES, DOCS)
        self.assertTrue(n["simulated"])
        self.assertEqual(n["text"], "Thirty newton metres.")
        self.assertEqual((n["author"]["id"], n["approver"]["id"], n["publisher"]["id"]),
                         ("3301", "5120", "5120"))
        other = self.store.add_answer(p["id"], JORDAN, "changed")
        self.store.approve(other["id"], Employee("9", "Lee", "lead", "Bay 1"))
        got = self.store.notes_for("brake-fluid-flush")
        self.assertEqual(got[0]["text"], "Thirty newton metres.")
        self.assertEqual(got[0]["approver"]["id"], "5120")
        self.store.remove_note(n["note_id"], DANA)
        self.assertEqual(self.store.notes_for("brake-fluid-flush"), [])
        p2, a2 = self.approved(key="k9")
        n2 = self.store.add_note(a2["id"], DANA, "brake-fluid-flush", TARN_BRAKES, DOCS)
        self.assertGreater(n2["note_id"], n["note_id"])

    def test_note_after_reapproval_snapshots_new_approver(self):
        p, a = self.approved()
        lee = Employee("9", "Lee", "lead", "Bay 1")
        self.store.approve(a["id"], lee)
        n = self.store.add_note(a["id"], DANA, "brake-fluid-flush", TARN_BRAKES, DOCS)
        self.assertEqual(n["approver"]["id"], "9")
        self.assertEqual(self.store.notes_for("brake-fluid-flush")[0]["approver"]["id"], "9")

    def test_double_submit_returns_existing_note(self):
        p, a = self.approved()
        n1 = self.store.add_note(a["id"], DANA, "brake-fluid-flush", TARN_BRAKES, DOCS)
        n2 = self.store.add_note(a["id"], DANA, "brake-fluid-flush", TARN_BRAKES, DOCS)
        self.assertEqual(n1, n2)
        self.assertEqual(len(self.store.notes_for("brake-fluid-flush")), 1)

    def test_severities_derive_from_schema(self):
        from typing import get_args
        from app import board, schemas
        self.assertEqual(board.SEVERITIES, get_args(schemas.Severity))

    def test_note_scope_must_be_confirmed(self):
        p, a = self.approved(vehicle=None, system=None)
        for scope in ({}, {"vehicle": "Larch pickup", "system": "brakes", "job": None},
                      {"vehicle": "Tarn sedan", "system": "engine", "job": None},
                      {"vehicle": "Tarn sedan", "system": None, "job": None}):
            with self.assertRaises(ValueError):
                self.store.add_note(a["id"], DANA, "brake-fluid-flush", scope, DOCS)
        self.store.add_note(a["id"], DANA, "brake-fluid-flush", TARN_BRAKES, DOCS)

    def test_note_job_bound(self):
        p, a = self.approved(job="oil-change", system="brakes")
        with self.assertRaises(ValueError):
            self.store.add_note(a["id"], DANA, "brake-fluid-flush", TARN_BRAKES, DOCS)
        p, a = self.approved(job="brake-fluid-flush", key="k2")
        scope = {**TARN_BRAKES, "job": "brake-fluid-flush"}
        self.store.add_note(a["id"], DANA, "brake-fluid-flush", scope, DOCS)


class PointerTests(Base):
    def test_identical_vs_related(self):
        red = self.post("Where is the red lift binder?", vehicle=None, system=None)
        self.assertIsNone(self.store.identical("Where is the blue lift binder?", None, None, None))
        hit = self.store.identical("  where is the RED lift   binder?", None, None, None)
        self.assertEqual(hit["id"], red["id"])
        self.assertNotIn("question", hit)
        self.assertEqual(self.store.related("Where is the blue lift binder?", None)["id"], red["id"])
        self.assertIsNone(self.store.identical("where is the red lift binder", None, None, None))

    def test_identical_needs_same_job(self):
        self.post("Where is the tool?", job="oil-change", system=None)
        self.assertIsNone(self.store.identical("Where is the tool?", "Tarn sedan",
                                               "brake-fluid-flush", None))
        self.assertIsNotNone(self.store.identical("Where is the tool?", "Tarn sedan",
                                                  "oil-change", None))
        self.assertIsNone(self.store.identical("Where is the tool?", "Tarn sedan", None, None))

    def test_related_needs_two_terms(self):
        p = self.post("Where is the red lift binder?", vehicle=None, system=None)
        self.assertIsNone(self.store.related("Which binder is on the shelf?", None))
        self.assertIsNotNone(self.store.related("Which lift binder is open?", None))
        self.assertIsNone(self.store.related("Where is the red lift binder?", "Tarn sedan"))

    def test_related_newest_on_tie(self):
        self.post("red lift binder", vehicle=None, system=None, key="a")
        newer = self.post("blue lift binder", vehicle=None, system=None, key="b")
        self.assertEqual(self.store.related("green lift binder", None)["id"], newer["id"])

    def test_alias_counts_once(self):
        self.post("brake fluid", vehicle=None, system=None)
        # "break" stands for itself and "brake": one source term, so one match, not two.
        self.assertIsNone(self.store.related("the break", None))
        self.assertIsNone(self.store.related("break light", None))
        self.assertIsNotNone(self.store.related("break fluid", None))


# The posts table as it was before tips: no `kind` column. A board file from then must still open.
OLD_SCHEMA = """
create table posts (
    id integer primary key autoincrement,
    author_id text not null, author_name text not null,
    question text not null, question_norm text not null,
    severity text not null, severity_classified integer not null,
    vehicle text, job text, system text,
    idempotency_key text not null, created_at text not null,
    unique (author_id, idempotency_key)
);
create table answers (
    id integer primary key autoincrement,
    post_id integer not null references posts(id),
    author_id text not null, author_name text not null,
    text text not null, created_at text not null
);
create table votes (
    answer_id integer not null references answers(id),
    voter_id text not null,
    primary key (answer_id, voter_id)
);
create table approvals (
    post_id integer primary key references posts(id),
    answer_id integer not null references answers(id),
    lead_id text not null, lead_name text not null, approved_at text not null
);
create table notes (
    note_id integer primary key autoincrement,
    post_id integer not null, answer_id integer not null, target_doc text not null,
    text text not null,
    author_id text not null, author_name text not null,
    approver_id text not null, approver_name text not null, approved_at text not null,
    publisher_id text not null, publisher_name text not null, published_at text not null,
    unique (answer_id, target_doc)
);
"""


class FailingAnswerInsert:
    """A connection whose answers insert fails; everything else goes to the real connection."""

    def __init__(self, conn):
        object.__setattr__(self, "_conn", conn)

    def __getattr__(self, name):
        return getattr(self._conn, name)

    def __setattr__(self, name, value):
        setattr(self._conn, name, value)

    def execute(self, sql, *args):
        if sql.lstrip().lower().startswith("insert into answers"):
            raise sqlite3.OperationalError("forced answer failure")
        return self._conn.execute(sql, *args)


class TipTests(Base):
    TIP = "Back the slide pins out by hand first; they strip."

    def tip(self, text=TIP, author=JORDAN, key="t1", vehicle="Tarn sedan",
            job="brake-fluid-flush", system="brakes"):
        return self.store.create_tip(author, text, vehicle, job, system, key)

    def test_tip_is_a_post_with_its_own_answer(self):
        t = self.tip()
        self.assertEqual(t["kind"], "tip")
        self.assertEqual((t["severity"], t["severity_classified"]), ("high", False))
        self.assertEqual((t["answer_count"], t["status"]), (1, "answered"))
        self.assertIsNone(t["latest_reply_at"])
        thread = self.store.get_post(t["id"])
        self.assertEqual(thread["question"], self.TIP)
        self.assertEqual([(a["author"]["id"], a["text"]) for a in thread["answers"]],
                         [(JORDAN.id, self.TIP)])
        self.assertEqual(self.post(key="q1")["kind"], "question")
        # The existing lead path: approve the self-answer, then note it on the tip's job document.
        answer = thread["answers"][0]["id"]
        self.store.approve(answer, DANA)
        scope = {**TARN_BRAKES, "job": "brake-fluid-flush"}
        note = self.store.add_note(answer, DANA, "brake-fluid-flush", scope, DOCS)
        self.assertEqual(note["text"], self.TIP)
        self.assertEqual(self.store.get_post(t["id"])["status"], "approved")
        self.assertEqual([n["note_id"] for n in self.store.notes_for("brake-fluid-flush")],
                         [note["note_id"]])

    def test_tip_rolls_back_when_its_answer_fails(self):
        real = self.store._connect
        self.store._connect = lambda: FailingAnswerInsert(real())
        with self.assertRaises(sqlite3.OperationalError):
            self.tip()
        self.store._connect = real
        self.assertEqual(self.store.list_posts(), [])
        self.assertIsNone(self.store.post_for_key(JORDAN.id, "t1"))
        with closing(sqlite3.connect(self.store.path)) as conn:
            self.assertEqual(conn.execute("select count(*) from posts").fetchone()[0], 0)
            self.assertEqual(conn.execute("select count(*) from answers").fetchone()[0], 0)

    def test_draft_key_conflicts_across_kinds_and_scope(self):
        text, scope = "Where is the bleeder wrench kept?", dict(
            vehicle="Tarn sedan", job="brake-fluid-flush", system="brakes")
        self.tip(text, key="a", **scope)
        with self.assertRaises(DraftConflict):
            self.post(text, key="a", **scope)
        self.post(text, key="b", **scope)
        with self.assertRaises(DraftConflict):
            self.tip(text, key="b", **scope)
        for change in ({"vehicle": "Larch pickup"}, {"vehicle": None},
                       {"job": "oil-change"}, {"job": None}, {"system": "engine"}):
            with self.subTest(change=change):
                with self.assertRaises(DraftConflict):
                    self.tip(text, key="a", **{**scope, **change})
                with self.assertRaises(DraftConflict):
                    self.post(text, key="b", **{**scope, **change})
        self.assertTrue(issubclass(DraftConflict, ValueError))
        first = self.store.post_for_key(JORDAN.id, "a")
        again = self.tip("  where is the BLEEDER wrench   kept? ", key="a", **scope)
        self.assertEqual(again["id"], first["id"])
        self.assertEqual(self.store.get_post(first["id"])["answer_count"], 1)
        self.assertEqual(len(self.store.get_post(first["id"])["answers"]), 1)
        self.assertEqual(self.post(text, key="b", **scope)["kind"], "question")
        self.assertEqual(len(self.store.list_posts()), 2)

    def test_kind_migration_keeps_old_boards(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        path = Path(d.name) / "old.sqlite3"
        with closing(sqlite3.connect(path)) as conn, conn:
            conn.executescript(OLD_SCHEMA)
            conn.execute(
                "insert into posts (author_id, author_name, question, question_norm, severity,"
                " severity_classified, vehicle, job, system, idempotency_key, created_at)"
                " values ('4417','Jordan R.','How tight?','how tight?','low',1,'Tarn sedan',"
                " 'brake-fluid-flush','brakes','old','2026-11-01T00:00:00+00:00')")
            conn.execute(
                "insert into answers (post_id, author_id, author_name, text, created_at)"
                " values (1,'3301','Chris P.','Thirty.','2026-11-01T01:00:00+00:00')")
            conn.execute(
                "insert into approvals values (1, 1, '5120', 'Dana M.',"
                " '2026-11-01T02:00:00+00:00')")
            conn.execute(
                "insert into notes (post_id, answer_id, target_doc, text, author_id,"
                " author_name, approver_id, approver_name, approved_at, publisher_id,"
                " publisher_name, published_at) values (1, 1, 'brake-fluid-flush', 'Thirty.',"
                " '3301', 'Chris P.', '5120', 'Dana M.', 'x', '5120', 'Dana M.', 'y')")
        # Deterministic race: an outside writer holds the write lock while a store opens the old
        # file, then adds `kind` itself. A store that checked the columns before taking the lock
        # would have seen no `kind` and then fail its ALTER with "duplicate column".
        errors = []

        def open_board():
            try:
                SqliteBoardStore(path)
            except BaseException as error:  # noqa: BLE001 - collected and asserted below
                errors.append(error)

        outside = sqlite3.connect(path, isolation_level=None)
        self.addCleanup(outside.close)
        outside.execute("begin immediate")
        opener = threading.Thread(target=open_board)
        opener.start()
        opener.join(timeout=0.5)
        self.assertTrue(opener.is_alive(), "the store did not wait for the write lock")
        outside.execute("alter table posts add column kind text not null default 'question'")
        outside.execute("commit")
        opener.join(timeout=10)
        self.assertFalse(opener.is_alive())
        self.assertEqual(errors, [])
        store = SqliteBoardStore(path)
        [post] = store.list_posts()
        self.assertEqual(post["kind"], "question")
        self.assertEqual(post["latest_reply_at"], "2026-11-01T01:00:00+00:00")
        thread = store.get_post(post["id"])
        self.assertEqual([(a["id"], a["text"], a["approved"]) for a in thread["answers"]],
                         [(1, "Thirty.", True)])
        self.assertEqual([n["text"] for n in store.notes_for("brake-fluid-flush")], ["Thirty."])
        self.assertEqual(store.identical("How tight?", "Tarn sedan", "brake-fluid-flush",
                                         "brakes")["id"], post["id"])

    def test_tips_are_never_an_ask_pointer(self):
        scope = ("Tarn sedan", "rear-brake-pads", "Brakes")
        tip = self.tip("weather zeppelin", key="t", vehicle=scope[0], job=scope[1],
                       system=scope[2])
        # Two content words on the exact scope: a question here would be identical and related.
        self.assertIsNone(self.store.identical("weather zeppelin", *scope))
        self.assertIsNone(self.store.related("weather zeppelin", "Tarn sedan"))
        self.assertIsNone(self.store.related("weather zeppelin forecast", "Tarn sedan"))
        question = self.store.create_post(JORDAN, "weather zeppelin", "low", True, *scope, "q")
        self.assertGreater(tip["id"], 0)
        self.assertEqual(self.store.identical("weather zeppelin", *scope)["id"], question["id"])
        self.assertEqual(self.store.related("weather zeppelin forecast", "Tarn sedan")["id"],
                         question["id"])
        newer = self.tip("weather zeppelin radar", key="t2", vehicle=scope[0], job=scope[1],
                         system=scope[2])
        self.assertGreater(newer["id"], question["id"])
        self.assertEqual(self.store.related("weather zeppelin radar", "Tarn sedan")["id"],
                         question["id"])

    def test_latest_reply_at_ignores_the_author(self):
        t = self.tip()
        self.assertIsNone(t["latest_reply_at"])
        self.store.add_answer(t["id"], JORDAN, "And grease them on the way back in.")
        self.assertIsNone(self.store.list_posts()[0]["latest_reply_at"])
        peer = self.store.add_answer(t["id"], CHRIS, "Good call.")
        listed = self.store.list_posts()[0]
        created = [a["created_at"] for a in self.store.get_post(t["id"])["answers"]
                   if a["id"] == peer["id"]][0]
        self.assertEqual(listed["latest_reply_at"], created)
        self.assertEqual(listed["latest_answer_at"], created)
        q = self.post(key="q")
        self.assertIsNone(q["latest_reply_at"])
        self.store.add_answer(q["id"], JORDAN, "Found it myself.")
        self.assertIsNone(self.store.get_post(q["id"])["latest_reply_at"])


if __name__ == "__main__":
    unittest.main()
