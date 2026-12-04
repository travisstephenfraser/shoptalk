"""Routes for reject, edit-on-approve, the activity log with undo, and Docs note history.

The store's rules are tested in tests/test_board_activity.py; these tests check the HTTP contract:
who may call each route, the status codes for each refusal, and that every response matches its
fixture in tests/fixtures/web/.
"""

import unittest

from tests.test_web import API, CHRIS, DANA, JORDAN, WebHarness

SCOPE = {"vehicle": "Tarn sedan", "system": "Brakes", "job": "front-brake-pads"}
DOC = "front-brake-pads"


class Flow(WebHarness):
    def answered(self, text="Torque them to spec, then recheck after ten miles."):
        post = self.new_post(job=DOC).json()
        answer = self.post(
            f"/api/board/posts/{post['id']}/answers", who=CHRIS, json={"text": text}
        ).json()
        return post, answer

    def thread(self, post_id):
        return self.get(f"/api/board/posts/{post_id}").json()

    def activity(self, who):
        return self.get("/api/activity", headers={"X-Employee-Id": who} if who else {})

    def undo(self, entry_id, who):
        return self.post(f"/api/activity/{entry_id}/undo", who=who)

    def noted(self):
        post, answer = self.answered()
        self.post(f"/api/board/answers/{answer['id']}/approve", who=DANA)
        note = self.post(
            f"/api/board/answers/{answer['id']}/note",
            who=DANA,
            json={"target_doc": DOC, "confirmed_scope": SCOPE},
        ).json()
        return post, answer, note


class RejectRouteTests(Flow):
    def test_lead_rejects_and_the_post_reopens(self):
        post, answer = self.answered()
        path = f"/api/board/answers/{answer['id']}/reject"
        self.assertEqual(self.post(path, who=CHRIS).status_code, 403)
        self.assertEqual(self.post(path).status_code, 401)
        rejected = self.post(path, who=DANA)
        self.assertEqual(rejected.status_code, 200)
        self.fixture("reject", rejected.json())
        self.assertEqual(
            (rejected.json()["post_id"], rejected.json()["answer_id"]),
            (post["id"], answer["id"]),
        )
        thread = self.thread(post["id"])
        self.assertEqual((thread["status"], thread["answers"]), ("open", []))
        self.assertEqual(self.post(path, who=DANA).status_code, 422)
        self.assertEqual(
            self.post("/api/board/answers/99999/reject", who=DANA).status_code, 404
        )

    def test_the_approved_answer_cannot_be_rejected(self):
        _, answer = self.answered()
        self.post(f"/api/board/answers/{answer['id']}/approve", who=DANA)
        self.assertEqual(
            self.post(f"/api/board/answers/{answer['id']}/reject", who=DANA).status_code,
            422,
        )


class ApproveEditRouteTests(Flow):
    def test_lead_edits_while_approving(self):
        post, answer = self.answered()
        path = f"/api/board/answers/{answer['id']}/approve"
        self.assertEqual(self.post(path, who=DANA, json={"text": "   "}).status_code, 422)
        done = self.post(path, who=DANA, json={"text": "Torque to spec. Recheck at 10 mi."})
        self.assertEqual(done.status_code, 200)
        self.fixture("approve", done.json())
        thread = self.thread(post["id"])
        self.assertEqual(thread["answers"][0]["text"], "Torque to spec. Recheck at 10 mi.")
        self.assertEqual(thread["status"], "approved")
        # The answer says a lead changed it, with the lead's role from the roster.
        self.assertEqual(thread["answers"][0]["edited_by"],
                         {"id": DANA, "name": "Dana M.", "role": "lead"})
        self.assertTrue(thread["answers"][0]["edited_at"])

    def test_approve_without_a_body_still_works(self):
        _, answer = self.answered()
        done = self.post(f"/api/board/answers/{answer['id']}/approve", who=DANA)
        self.assertEqual(done.status_code, 200)

    def test_technician_cannot_edit_or_approve(self):
        _, answer = self.answered()
        path = f"/api/board/answers/{answer['id']}/approve"
        self.assertEqual(self.post(path, who=CHRIS, json={"text": "mine"}).status_code, 403)


class ActivityRouteTests(Flow):
    def test_activity_lists_my_changes_with_status(self):
        post, answer = self.answered()
        self.assertEqual(self.activity(None).status_code, 401)
        mine = self.activity(JORDAN)
        self.assertEqual(mine.status_code, 200)
        self.fixture("activity", mine.json())
        [entry] = mine.json()["entries"]
        self.assertEqual(
            (entry["kind"], entry["post_id"], entry["status"]),
            ("question", post["id"], "answered"),
        )
        self.assertEqual((entry["undoable"], entry["blocked"]), (False, "answered"))
        [chris] = self.activity(CHRIS).json()["entries"]
        self.assertEqual((chris["kind"], chris["answer_id"]), ("answer", answer["id"]))

    def test_undo_my_answer(self):
        post, answer = self.answered()
        [entry] = self.activity(CHRIS).json()["entries"]
        self.assertEqual(self.undo(entry["id"], JORDAN).status_code, 403)
        self.assertEqual(self.undo(entry["id"], None).status_code, 401)
        undone = self.undo(entry["id"], CHRIS)
        self.assertEqual(undone.status_code, 200)
        self.fixture("undo", undone.json())
        self.assertEqual(
            (undone.json()["kind"], undone.json()["undo_of"]), ("undo", entry["id"])
        )
        self.assertEqual(self.thread(post["id"])["answers"], [])
        self.assertEqual(self.undo(entry["id"], CHRIS).status_code, 422)
        self.assertEqual(self.undo(99999, CHRIS).status_code, 404)

    def test_undo_my_question_withdraws_it(self):
        post = self.new_post().json()
        [entry] = self.activity(JORDAN).json()["entries"]
        self.assertEqual(self.undo(entry["id"], JORDAN).status_code, 200)
        self.assertEqual(self.get(f"/api/board/posts/{post['id']}").status_code, 404)
        listed = self.get("/api/board/posts").json()["posts"]
        self.assertNotIn(post["id"], [p["id"] for p in listed])

    def test_undo_an_approval_takes_the_note_back(self):
        post, _, _ = self.noted()
        approve = next(
            e for e in self.activity(DANA).json()["entries"] if e["kind"] == "approve"
        )
        self.assertEqual(self.undo(approve["id"], DANA).status_code, 200)
        thread = self.thread(post["id"])
        self.assertEqual((thread["status"], thread["notes"]), ("answered", []))
        self.assertEqual(self.get(f"/api/docs/{DOC}").json()["notes"], [])


class DocHistoryRouteTests(Flow):
    def test_history_and_restore(self):
        _, _, note = self.noted()
        self.client.delete(
            f"/api/board/notes/{note['note_id']}", headers={**API, "X-Employee-Id": DANA}
        )
        history = self.get(f"/api/docs/{DOC}/history")
        self.assertEqual(history.status_code, 200)
        self.fixture("doc-history", history.json())
        versions = history.json()["versions"]
        self.assertEqual(
            [v["change"] for v in versions], ["note_removed", "note_added"]
        )
        self.assertEqual(versions[1]["notes"][0]["note_id"], note["note_id"])
        self.assertEqual(versions[1]["actor"]["role"], "lead")
        path = f"/api/docs/{DOC}/restore"
        older = {"version_id": versions[1]["id"]}
        self.assertEqual(self.post(path, who=JORDAN, json=older).status_code, 403)
        self.assertEqual(self.post(path, json=older).status_code, 401)
        self.assertEqual(
            self.post(path, who=DANA, json={"version_id": versions[0]["id"]}).status_code,
            422,
        )
        self.assertEqual(
            self.post(path, who=DANA, json={"version_id": 99999}).status_code, 404
        )
        restored = self.post(path, who=DANA, json=older)
        self.assertEqual(restored.status_code, 200)
        self.fixture("restore", restored.json())
        self.assertEqual(restored.json()["restored_from"], versions[1]["id"])
        notes = self.get(f"/api/docs/{DOC}").json()["notes"]
        self.assertEqual([n["note_id"] for n in notes], [note["note_id"]])

    def test_unknown_doc_is_404(self):
        self.assertEqual(self.get("/api/docs/no-such-doc/history").status_code, 404)
        self.assertEqual(
            self.post("/api/docs/no-such-doc/restore", who=DANA, json={"version_id": 1})
            .status_code,
            404,
        )

    def test_a_doc_with_no_changes_has_no_versions(self):
        self.assertEqual(self.get(f"/api/docs/{DOC}/history").json()["versions"], [])


class SessionEditTests(Flow):
    mode = "session"

    def test_session_refuses_an_edited_approval(self):
        # Session mode only accepts approved script lines, so a lead's free-text edit is refused.
        p = self.store.create_post(
            self.roster_person(JORDAN), "q", "low", True, None, None, None, "k1"
        )
        a = self.store.add_answer(p["id"], self.roster_person(CHRIS), "a")
        path = f"/api/board/answers/{a['id']}/approve"
        refused = self.post(path, who=DANA, json={"text": "rewritten"})
        self.assertEqual(refused.status_code, 422)
        self.assertEqual(refused.json()["error"]["detail"], "not_in_script")
        self.assertEqual(self.thread(p["id"])["answers"][0]["text"], "a")

    def roster_person(self, person_id):
        return next(p for p in self.roster if p.id == person_id)


if __name__ == "__main__":
    unittest.main()
