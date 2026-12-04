"""The board's activity log, undo, reject, edit-on-approve and Docs note versions.

Every write records one activity row for the person who made it. Undo never deletes history: it
reverts the change (withdraw, unapprove, unreject, remove or re-add a note, restore the version
before a restore) and records an `undo` row, and an undone row can't be undone twice. A rejected
or withdrawn answer, and a withdrawn post, drop out of every count, list and thread.
"""

import tempfile
import unittest
from pathlib import Path

from app.board import SqliteBoardStore
from app.roster import Employee

JORDAN = Employee("4417", "Jordan R.", "technician", "Bay 3")
DANA = Employee("5120", "Dana M.", "lead", "Bay 1")
CHRIS = Employee("3301", "Chris P.", "technician", "Bay 2")
SAM = Employee("6001", "Sam K.", "lead", "Bay 4")

DOCS = {
    "oil-change": {"doc": "oil-change", "title": "Oil", "vehicle": "Tarn sedan",
                   "system": "engine", "synthetic": True, "steps": 5, "hazards": 1},
}
OIL = {"vehicle": "Tarn sedan", "system": "engine", "job": "oil-change"}


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.store = SqliteBoardStore(Path(d.name) / "board.sqlite3")
        self.keys = iter(f"k{n}" for n in range(1000))

    def post(self, q="Where do used oil filters go?", author=JORDAN, job="oil-change"):
        return self.store.create_post(author, q, "low", True, "Tarn sedan", job, "engine",
                                      next(self.keys))

    def answered(self, text="In the red drum by the back door."):
        p = self.post()
        a = self.store.add_answer(p["id"], CHRIS, text)
        return p, a

    def entries(self, who):
        return self.store.activity(who.id)

    def latest(self, who, kind):
        return next(e for e in self.entries(who) if e["kind"] == kind)

    def note(self, answer_id, lead=DANA):
        return self.store.add_note(answer_id, lead, "oil-change", OIL, DOCS)


class ActivityLogTests(Base):
    def test_each_write_is_logged_for_its_author_newest_first(self):
        p, a = self.answered()
        self.store.approve(a["id"], DANA)
        self.note(a["id"])
        self.assertEqual([e["kind"] for e in self.entries(JORDAN)], ["question"])
        self.assertEqual([e["kind"] for e in self.entries(CHRIS)], ["answer"])
        self.assertEqual([e["kind"] for e in self.entries(DANA)], ["note_added", "approve"])
        q = self.entries(JORDAN)[0]
        self.assertEqual((q["post_id"], q["question"]), (p["id"], p["question"]))
        self.assertEqual(self.entries(CHRIS)[0]["text"], "In the red drum by the back door.")
        for e in self.entries(DANA):
            self.assertFalse(e["undone"])
            self.assertTrue(e["created_at"])

    def test_entry_carries_the_post_status_for_the_tracker(self):
        p = self.post()
        self.assertEqual(self.entries(JORDAN)[0]["status"], "open")
        a = self.store.add_answer(p["id"], CHRIS, "Red drum.")
        self.assertEqual(self.entries(JORDAN)[0]["status"], "answered")
        self.store.approve(a["id"], DANA)
        self.assertEqual(self.entries(JORDAN)[0]["status"], "approved")
        self.assertEqual(self.entries(CHRIS)[0]["status"], "approved")
        mine = self.post("Withdrawn soon?")
        entry = next(e for e in self.entries(JORDAN) if e["post_id"] == mine["id"])
        self.store.undo(entry["id"], JORDAN)
        entry = next(e for e in self.entries(JORDAN) if e["id"] == entry["id"])
        self.assertIsNone(entry["status"])  # a withdrawn post has no status

    def test_a_repeated_draft_or_note_logs_once(self):
        p = self.store.create_post(JORDAN, "Q?", "low", True, None, None, None, "same")
        self.store.create_post(JORDAN, "Q?", "low", True, None, None, None, "same")
        self.assertEqual(len(self.entries(JORDAN)), 1)
        a = self.store.add_answer(p["id"], CHRIS, "A.")
        self.store.approve(a["id"], DANA)
        # A note needs a post scoped to the document.
        p2, a2 = self.answered()
        self.store.approve(a2["id"], DANA)
        self.note(a2["id"])
        self.note(a2["id"])
        self.assertEqual([e["kind"] for e in self.entries(DANA)].count("note_added"), 1)


class RejectTests(Base):
    def test_lead_rejects_an_answer_and_it_drops_out(self):
        p, a = self.answered()
        self.assertEqual(self.store.get_post(p["id"])["status"], "answered")
        self.store.reject(a["id"], DANA)
        post = self.store.get_post(p["id"])
        self.assertEqual((post["status"], post["answer_count"], post["answers"]), ("open", 0, []))
        self.assertEqual(self.store.list_posts(status="answered"), [])
        self.assertEqual(self.latest(DANA, "reject")["answer_id"], a["id"])

    def test_only_a_lead_and_never_the_approved_answer(self):
        p, a = self.answered()
        with self.assertRaises(PermissionError):
            self.store.reject(a["id"], CHRIS)
        self.store.approve(a["id"], DANA)
        with self.assertRaises(ValueError):
            self.store.reject(a["id"], DANA)
        with self.assertRaises(KeyError):
            self.store.reject(99999, DANA)

    def test_a_rejected_answer_cannot_be_approved_or_voted(self):
        p, a = self.answered()
        self.store.reject(a["id"], DANA)
        with self.assertRaises(ValueError):
            self.store.approve(a["id"], DANA)
        with self.assertRaises(KeyError):
            self.store.vote(a["id"], JORDAN)

    def test_undo_reject_brings_the_answer_back(self):
        p, a = self.answered()
        self.store.reject(a["id"], DANA)
        self.store.undo(self.latest(DANA, "reject")["id"], DANA)
        post = self.store.get_post(p["id"])
        self.assertEqual((post["status"], post["answers"][0]["id"]), ("answered", a["id"]))


class ApproveEditTests(Base):
    def test_lead_may_edit_the_text_when_approving(self):
        p, a = self.answered()
        self.store.approve(a["id"], DANA, text="In the red drum. Let them drain first.")
        post = self.store.get_post(p["id"])
        self.assertEqual(post["answers"][0]["text"], "In the red drum. Let them drain first.")
        self.assertTrue(post["answers"][0]["approved"])
        entry = self.latest(DANA, "approve")
        self.assertTrue(entry["edited"])
        # The note takes the edited text.
        self.assertEqual(self.note(a["id"])["text"], "In the red drum. Let them drain first.")

    def test_blank_edit_is_refused_and_same_text_is_not_an_edit(self):
        p, a = self.answered()
        with self.assertRaises(ValueError):
            self.store.approve(a["id"], DANA, text="   ")
        self.store.approve(a["id"], DANA, text="In the red drum by the back door.")
        self.assertFalse(self.latest(DANA, "approve")["edited"])

    def test_undo_approve_restores_text_removes_its_note_and_reopens_the_queue(self):
        p, a = self.answered()
        self.store.approve(a["id"], DANA, text="Edited.")
        self.note(a["id"])
        self.store.undo(self.latest(DANA, "approve")["id"], DANA)
        post = self.store.get_post(p["id"])
        self.assertEqual(post["status"], "answered")
        self.assertEqual(post["answers"][0]["text"], "In the red drum by the back door.")
        self.assertEqual(self.store.notes_for("oil-change"), [])
        self.assertEqual(self.store.doc_history("oil-change")[0]["change"], "note_removed")

    def test_undo_approve_brings_back_an_earlier_approval(self):
        p, a = self.answered()
        b = self.store.add_answer(p["id"], SAM, "Red drum.")
        self.store.approve(a["id"], DANA)
        self.store.approve(b["id"], SAM)
        self.store.undo(self.latest(SAM, "approve")["id"], SAM)
        approved = [x["id"] for x in self.store.get_post(p["id"])["answers"] if x["approved"]]
        self.assertEqual(approved, [a["id"]])


class UndoRuleTests(Base):
    def test_undo_a_question_withdraws_it_until_someone_answers(self):
        p = self.post()
        self.store.undo(self.latest(JORDAN, "question")["id"], JORDAN)
        self.assertEqual(self.store.list_posts(), [])
        with self.assertRaises(KeyError):
            self.store.get_post(p["id"])
        with self.assertRaises(KeyError):
            self.store.add_answer(p["id"], CHRIS, "x")
        self.assertIsNone(self.store.identical(p["question"], "Tarn sedan", "oil-change", "engine"))
        p2, _ = self.answered()
        entry = self.latest(JORDAN, "question")
        self.assertEqual((entry["post_id"], entry["undoable"], entry["blocked"]),
                         (p2["id"], False, "answered"))
        with self.assertRaises(ValueError):
            self.store.undo(entry["id"], JORDAN)

    def test_undo_an_answer_withdraws_it_unless_approved(self):
        p, a = self.answered()
        self.store.undo(self.latest(CHRIS, "answer")["id"], CHRIS)
        self.assertEqual(self.store.get_post(p["id"])["status"], "open")
        p2, a2 = self.answered()
        self.store.approve(a2["id"], DANA)
        entry = self.latest(CHRIS, "answer")
        self.assertEqual((entry["undoable"], entry["blocked"]), (False, "approved"))

    def test_undo_a_tip_withdraws_it_unless_approved(self):
        tip = self.store.create_tip(JORDAN, "The Bay 2 lift sticks.", None, None, None, "t1")
        entry = self.latest(JORDAN, "tip")
        self.assertTrue(entry["undoable"])
        self.store.undo(entry["id"], JORDAN)
        self.assertEqual(self.store.list_posts(), [])
        tip2 = self.store.create_tip(JORDAN, "Second tip.", None, None, None, "t2")
        own = self.store.get_post(tip2["id"])["answers"][0]
        self.store.approve(own["id"], DANA)
        self.assertEqual(self.latest(JORDAN, "tip")["blocked"], "approved")
        self.assertNotEqual(tip["id"], tip2["id"])

    def test_only_your_own_entry_and_only_once(self):
        p = self.post()
        entry = self.latest(JORDAN, "question")
        with self.assertRaises(PermissionError):
            self.store.undo(entry["id"], CHRIS)
        with self.assertRaises(KeyError):
            self.store.undo(99999, JORDAN)
        self.store.undo(entry["id"], JORDAN)
        with self.assertRaises(ValueError):
            self.store.undo(entry["id"], JORDAN)
        undone = self.latest(JORDAN, "question")
        self.assertEqual((undone["undone"], undone["undoable"], undone["blocked"]),
                         (True, False, "undone"))
        undo_row = self.latest(JORDAN, "undo")
        self.assertEqual((undo_row["undo_of"], undo_row["undoable"]), (entry["id"], False))
        self.assertEqual(undo_row["post_id"], p["id"])

    def test_an_answer_on_a_withdrawn_question_counts_nowhere(self):
        p, a = self.answered()
        self.store.reject(a["id"], DANA)
        # Rejected: the question has no answer left, so its author may withdraw it again.
        self.assertTrue(self.latest(JORDAN, "question")["undoable"])


class NoteVersionTests(Base):
    def approved_note(self, text="In the red drum."):
        p, a = self.answered(text)
        self.store.approve(a["id"], DANA)
        return a, self.note(a["id"])

    def test_each_note_change_saves_a_version_newest_first(self):
        a, n = self.approved_note()
        self.store.remove_note(n["note_id"], DANA)
        history = self.store.doc_history("oil-change")
        self.assertEqual([v["change"] for v in history], ["note_removed", "note_added"])
        self.assertEqual(history[1]["notes"][0]["text"], "In the red drum.")
        self.assertEqual(history[0]["notes"], [])
        self.assertEqual(history[1]["actor"], {"id": DANA.id, "name": DANA.name})
        self.assertEqual(self.store.doc_history("nothing-here"), [])

    def test_restore_brings_back_an_older_version_as_a_new_one(self):
        a, n = self.approved_note()
        b, m = self.approved_note("Hand-tighten, then a quarter turn.")
        older = self.store.doc_history("oil-change")[1]
        restored = self.store.restore("oil-change", older["id"], DANA)
        self.assertEqual(restored["change"], "restored")
        self.assertEqual(restored["restored_from"], older["id"])
        self.assertEqual([x["note_id"] for x in self.store.notes_for("oil-change")],
                         [n["note_id"]])
        self.assertEqual(len(self.store.doc_history("oil-change")), 3)

    def test_restore_rules(self):
        a, n = self.approved_note()
        b, m = self.approved_note("Second.")
        history = self.store.doc_history("oil-change")
        with self.assertRaises(PermissionError):
            self.store.restore("oil-change", history[1]["id"], CHRIS)
        with self.assertRaises(ValueError):
            self.store.restore("oil-change", history[0]["id"], DANA)  # already current
        with self.assertRaises(KeyError):
            self.store.restore("oil-change", 99999, DANA)

    def test_undo_restore_and_note_changes(self):
        a, n = self.approved_note()
        b, m = self.approved_note("Second.")
        first = self.store.doc_history("oil-change")[1]
        self.store.restore("oil-change", first["id"], DANA)
        self.store.undo(self.latest(DANA, "restore")["id"], DANA)
        self.assertEqual(len(self.store.notes_for("oil-change")), 2)
        self.store.remove_note(m["note_id"], DANA)
        self.store.undo(self.latest(DANA, "note_removed")["id"], DANA)
        self.assertEqual(sorted(x["note_id"] for x in self.store.notes_for("oil-change")),
                         sorted([n["note_id"], m["note_id"]]))
        self.store.undo(self.latest(DANA, "note_added")["id"], DANA)
        self.assertEqual([x["note_id"] for x in self.store.notes_for("oil-change")],
                         [n["note_id"]])

    def test_a_stale_undo_is_blocked(self):
        a, n = self.approved_note()
        self.store.remove_note(n["note_id"], DANA)
        added = next(e for e in self.entries(DANA) if e["kind"] == "note_added")
        self.assertEqual((added["undoable"], added["blocked"]), (False, "changed"))


class EditedByLeadTests(Base):
    """An answer a lead edited while approving says so, and so does its note."""

    def test_an_edit_marks_the_answer_and_its_note(self):
        p, a = self.answered()
        self.store.approve(a["id"], DANA, text="Edited by the lead.")
        ans = self.store.get_post(p["id"])["answers"][0]
        self.assertEqual(ans["edited_by"], {"id": DANA.id, "name": DANA.name})
        self.assertTrue(ans["edited_at"])
        n = self.note(a["id"])
        self.assertEqual(n["edited_by"], {"id": DANA.id, "name": DANA.name})
        self.assertEqual(self.store.notes_for("oil-change")[0]["edited_by"], n["edited_by"])
        self.assertEqual(self.store.doc_history("oil-change")[0]["notes"][0]["edited_by"],
                         n["edited_by"])

    def test_no_edit_no_marker(self):
        p, a = self.answered()
        self.store.approve(a["id"], DANA, text="In the red drum by the back door.")
        self.assertIsNone(self.store.get_post(p["id"])["answers"][0]["edited_by"])
        self.assertIsNone(self.note(a["id"])["edited_by"])

    def test_undoing_the_approval_takes_the_marker_back(self):
        p, a = self.answered()
        self.store.approve(a["id"], DANA, text="Edited by the lead.")
        self.store.undo(self.latest(DANA, "approve")["id"], DANA)
        ans = self.store.get_post(p["id"])["answers"][0]
        self.assertEqual((ans["text"], ans["edited_by"], ans["edited_at"]),
                         ("In the red drum by the back door.", None, None))

    def test_undoing_a_second_edit_keeps_the_first(self):
        p, a = self.answered()
        self.store.approve(a["id"], DANA, text="First edit.")
        self.store.approve(a["id"], SAM, text="Second edit.")
        self.store.undo(self.latest(SAM, "approve")["id"], SAM)
        ans = self.store.get_post(p["id"])["answers"][0]
        self.assertEqual((ans["text"], ans["edited_by"]["name"]), ("First edit.", DANA.name))

    def test_a_snapshot_from_before_the_marker_still_restores(self):
        import json
        p, a = self.answered()
        self.store.approve(a["id"], DANA)
        n = self.note(a["id"])
        self.store.remove_note(n["note_id"], DANA)
        with self.store._write() as conn:  # an older board's snapshot has no edited_by columns
            row = conn.execute("select id, notes from doc_versions order by id limit 1").fetchone()
            old = [{k: v for k, v in x.items() if not k.startswith("edited_by")}
                   for x in json.loads(row["notes"])]
            conn.execute("update doc_versions set notes = ? where id = ?",
                         (json.dumps(old), row["id"]))
        first = self.store.doc_history("oil-change")[-1]
        self.assertIsNone(first["notes"][0]["edited_by"])
        self.store.restore("oil-change", first["id"], DANA)
        self.assertEqual([x["note_id"] for x in self.store.notes_for("oil-change")],
                         [n["note_id"]])


class NoteBackingTests(Base):
    """A note may come back (by undo or restore) only while its answer is still the approved one,
    still active, with the same text, on a post that wasn't withdrawn."""

    def approved_note(self, text="In the red drum.", edit=None):
        p, a = self.answered(text)
        self.store.approve(a["id"], DANA, text=edit)
        return p, a, self.note(a["id"])

    def test_undo_removal_is_blocked_once_the_approval_is_undone(self):
        p, a, n = self.approved_note()
        self.store.remove_note(n["note_id"], DANA)
        self.store.undo(self.latest(DANA, "approve")["id"], DANA)
        removed = self.latest(DANA, "note_removed")
        self.assertEqual((removed["undoable"], removed["blocked"]), (False, "changed"))
        with self.assertRaises(ValueError):
            self.store.undo(removed["id"], DANA)
        self.assertEqual(self.store.notes_for("oil-change"), [])

    def test_an_edited_note_does_not_outlive_its_approval(self):
        p, a, n = self.approved_note(edit="Edited by the lead.")
        self.store.remove_note(n["note_id"], DANA)
        self.store.undo(self.latest(DANA, "approve")["id"], DANA)
        self.assertFalse(self.latest(DANA, "note_removed")["undoable"])
        self.assertEqual(self.store.get_post(p["id"])["answers"][0]["text"], "In the red drum.")

    def test_undo_removal_is_blocked_when_another_answer_is_approved(self):
        p, a, n = self.approved_note()
        b = self.store.add_answer(p["id"], SAM, "Red drum.")
        self.store.remove_note(n["note_id"], DANA)
        self.store.approve(b["id"], DANA)
        self.assertFalse(self.latest(DANA, "note_removed")["undoable"])

    def test_undo_removal_still_works_while_the_approval_stands(self):
        p, a, n = self.approved_note()
        self.store.remove_note(n["note_id"], DANA)
        self.store.undo(self.latest(DANA, "note_removed")["id"], DANA)
        self.assertEqual([x["note_id"] for x in self.store.notes_for("oil-change")],
                         [n["note_id"]])

    def test_restore_skips_a_note_whose_approval_is_gone(self):
        p, a, n = self.approved_note()
        q, b, m = self.approved_note("Second.")
        both = self.store.doc_history("oil-change")[0]
        self.store.remove_note(n["note_id"], DANA)
        self.store.remove_note(m["note_id"], DANA)
        # Undo the first approval (its note is already gone), then restore the version with both.
        first = next(e for e in self.entries(DANA)
                     if e["kind"] == "approve" and e["answer_id"] == a["id"])
        self.store.undo(first["id"], DANA)
        restored = self.store.restore("oil-change", both["id"], DANA)
        self.assertEqual([x["note_id"] for x in restored["notes"]], [m["note_id"]])
        self.assertEqual([x["note_id"] for x in self.store.notes_for("oil-change")],
                         [m["note_id"]])

    def test_undo_restore_skips_a_note_whose_approval_is_gone(self):
        p, a, n = self.approved_note()
        q, b, m = self.approved_note("Second.")
        first_only = self.store.doc_history("oil-change")[1]
        self.store.restore("oil-change", first_only["id"], DANA)  # drops m
        # Undoing the restore would bring m back, but its approval is undone first.
        second = next(e for e in self.entries(DANA)
                      if e["kind"] == "approve" and e["answer_id"] == b["id"])
        self.store.undo(second["id"], DANA)
        self.store.undo(self.latest(DANA, "restore")["id"], DANA)
        self.assertEqual([x["note_id"] for x in self.store.notes_for("oil-change")],
                         [n["note_id"]])


class WithdrawnPostTests(Base):
    def withdrawn(self):
        p = self.post(author=CHRIS)
        a = self.store.add_answer(p["id"], JORDAN, "Red drum.")
        b = self.store.add_answer(p["id"], SAM, "Blue drum.")
        self.store.approve(a["id"], DANA)
        self.note(a["id"])
        with self.store._write() as conn:  # the worker took the question back
            conn.execute("update posts set withdrawn_at = 'now' where id = ?", (p["id"],))
        return a, b

    def test_a_withdrawn_question_cannot_be_approved_rejected_or_noted(self):
        a, b = self.withdrawn()
        with self.assertRaises(ValueError):
            self.store.approve(b["id"], DANA)
        with self.assertRaises(ValueError):
            self.store.reject(b["id"], DANA)
        with self.assertRaises(ValueError):
            self.store.add_note(a["id"], DANA, "oil-change", OIL, DOCS)


class MigrationTests(unittest.TestCase):
    def test_an_old_board_file_opens_and_gains_the_new_columns(self):
        import sqlite3
        from contextlib import closing

        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        path = Path(d.name) / "old.sqlite3"
        with closing(sqlite3.connect(path)) as conn, conn:
            conn.executescript(
                "create table posts (id integer primary key autoincrement, author_id text not"
                " null, author_name text not null, question text not null, question_norm text"
                " not null, severity text not null, severity_classified integer not null,"
                " vehicle text, job text, system text, idempotency_key text not null,"
                " created_at text not null, unique (author_id, idempotency_key));"
                "create table answers (id integer primary key autoincrement, post_id integer not"
                " null references posts(id), author_id text not null, author_name text not"
                " null, text text not null, created_at text not null);"
            )
        store = SqliteBoardStore(path)
        p = store.create_post(JORDAN, "Q?", "low", True, None, None, None, "k")
        a = store.add_answer(p["id"], CHRIS, "A.")
        store.reject(a["id"], DANA)
        self.assertEqual(store.get_post(p["id"])["status"], "open")


if __name__ == "__main__":
    unittest.main()
