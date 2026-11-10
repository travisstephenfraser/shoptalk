"""The test-only app behind the browser acceptance: every scripted state through the real routes,
the seeded board, no network, and never reachable from the product's launchers or package."""

import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from app import testing_app
from tests.test_transcribe import wav
from tests.test_web import make_static

ROOT = Path(__file__).resolve().parent.parent
PORT = testing_app.DEFAULT_PORT
BASE = f"http://127.0.0.1:{PORT}"
TARN, LARCH = "Tarn sedan", "Larch pickup"
REAR = "what's the torque on the rear caliper bracket bolts"
FRONT = "how tight do the front caliper bracket bolts go"
JACK = "can i work under the car on just the jack"
STEPS = "walk me through the rear brake pad replacement"
LUGS = "what is the lug nut torque"
BEARING = "What's the torque on the rear wheel bearing nut?"
PLUGS = "what's the torque for the spark plugs"
UNMATCHED = "weather zeppelin radar"

# (question, chip) -> (verdict, how the front end shows it). The specs in web/e2e rely on these.
STATES = {
    (REAR, None): ("PASS", "pass"),
    (REAR, TARN): ("PASS", "pass"),
    (FRONT, None): ("NONE", "chooser"),
    (FRONT, TARN): ("PASS", "pass"),
    (FRONT, LARCH): ("FAIL", "fail"),
    (JACK, TARN): ("QUOTED", "quoted_hazard"),
    (STEPS, TARN): ("QUOTED", "quoted_steps"),
    (LUGS, None): ("NONE", "chooser"),
    (BEARING, TARN): ("NONE", "none_identical"),
    (PLUGS, TARN): ("NONE", "none_related"),
    (PLUGS, None): ("NONE", "none"),
    (PLUGS, LARCH): ("ERROR", "error"),
    (UNMATCHED, None): ("NONE", "none"),
}
SESSION_LINES = {REAR, FRONT, JACK, LUGS, BEARING, PLUGS}


def shown(body) -> str:
    """The front end's answer state (web/src/ask/answer.ts answerState), plus the pointer kind."""
    if body["verdict"] == "ERROR" or body["cancelled"]:
        return "error"
    if body["candidates"]:
        return "chooser"
    if body["verdict"] == "NONE":
        if body["board"] is None:
            return "none"
        return "none_identical" if body["board"]["identical"] else "none_related"
    if body["verdict"] == "FAIL":
        return "fail"
    if body["verdict"] == "QUOTED":
        hazard = body["type"] == "hazard" or any(
            s["type"] == "hazard" for s in body["sources"]
        )
        return "quoted_hazard" if hazard else "quoted_steps"
    return "pass"


class Harness(unittest.TestCase):
    mode = "team"

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.built = testing_app.build(
            self.mode,
            data_dir=self.root / "data",
            static=make_static(self.root),
            port=PORT,
        )
        self.addCleanup(self.built.services.close)
        self.client = TestClient(self.built.app, base_url=BASE)
        self.addCleanup(self.client.close)
        page = self.client.get("/").text
        token = page.split('name="shoptalk-token" content="', 1)[1].split('"', 1)[0]
        self.api = {"Authorization": f"Bearer {token}", "X-ShopTalk": "1"}

    def ask(self, text, vehicle=None):
        body = {
            "request_id": str(uuid4()),
            "text": text,
            "vehicle": vehicle,
            "job": None,
        }
        return self.client.post("/api/ask", headers=self.api, json=body)


class TeamStates(Harness):
    def test_every_scripted_state_through_the_real_routes(self):
        for (text, vehicle), (verdict, state) in STATES.items():
            with self.subTest(text=text, vehicle=vehicle):
                response = self.ask(text, vehicle)
                self.assertEqual(response.status_code, 200)
                body = response.json()
                self.assertEqual((body["verdict"], shown(body)), (verdict, state))

    def test_seeded_board(self):
        posts = self.client.get("/api/board/posts", headers=self.api).json()["posts"]
        by_status = {}
        for p in posts:
            by_status.setdefault(p["status"], []).append(p)
        self.assertEqual(set(by_status), {"open", "answered", "approved"})
        self.assertIn("high", {p["severity"] for p in by_status["open"]})
        roster = {"Jordan R.", "Dana M.", "Chris P.", "Priya S."}
        self.assertLessEqual({p["author"]["name"] for p in posts}, roster)
        thread = self.client.get(
            f"/api/board/posts/{self.built.seeded['approved']}", headers=self.api
        ).json()
        self.assertTrue(thread["approved"])
        self.assertEqual(thread["approval"]["lead"]["name"], "Dana M.")
        self.assertEqual(len(thread["notes"]), 1)
        doc = self.client.get("/api/docs/front-brake-pads", headers=self.api).json()
        self.assertEqual(
            [n["text"] for n in doc["notes"]], [testing_app.APPROVED_ANSWER]
        )

    def test_seed_is_the_same_every_run(self):
        def board(built):
            return [
                (p["question"], p["status"], p["severity"], p["answer_count"], p["author"]["id"])
                for p in built.board.list_posts()
            ]

        again = testing_app.build(
            "team", data_dir=self.root / "again", static=self.root / "static", port=PORT
        )
        self.addCleanup(again.services.close)
        self.assertEqual(board(self.built), board(again))
        self.assertEqual(self.built.seeded, again.seeded)

    def test_no_network_call(self):
        attempts = []

        def refuse(*args, **kwargs):
            attempts.append(args)
            raise OSError("network refused in the testing app")

        with (
            patch.object(socket.socket, "connect", refuse),
            patch.object(socket, "create_connection", refuse),
        ):
            for text, vehicle in STATES:
                self.assertEqual(self.ask(text, vehicle).status_code, 200)
            posted = self.client.post(
                "/api/board/posts",
                headers={**self.api, "X-Employee-Id": "4417"},
                json={
                    "question": "Does the Tarn need new caliper bolts?",
                    "vehicle": TARN,
                    "job": None,
                    "system": None,
                    "idempotency_key": uuid4().hex,
                },
            )
            self.assertEqual(posted.status_code, 200)
            heard = self.client.post(
                "/api/transcribe",
                headers=self.api,
                data={"request_id": str(uuid4())},
                files={"file": ("q.wav", wav(), "audio/wav")},
            )
            self.assertEqual(heard.json()["heard"], testing_app.HEARD)
        self.assertEqual(attempts, [])


class SessionStates(Harness):
    mode = "session"

    def test_catalog_lines_reach_their_states(self):
        for (text, vehicle), (verdict, state) in STATES.items():
            if text not in SESSION_LINES:
                continue
            with self.subTest(text=text, vehicle=vehicle):
                body = self.ask(text, vehicle).json()
                self.assertEqual((body["verdict"], shown(body)), (verdict, state))

    def test_free_text_is_refused(self):
        response = self.ask(STEPS, TARN)
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["error"]["detail"], "not_in_script")


class SessionBoardIsolation(unittest.TestCase):
    def build(self, mode, data_dir, static):
        built = testing_app.build(mode, data_dir=data_dir, static=static, port=PORT)
        self.addCleanup(built.services.close)
        client = TestClient(built.app, base_url=BASE)
        self.addCleanup(client.close)
        page = client.get("/").text
        token = page.split('name="shoptalk-token" content="', 1)[1].split('"', 1)[0]
        return built, client, {"Authorization": f"Bearer {token}", "X-ShopTalk": "1"}

    def test_testing_app_session_board_is_separate(self):
        # Codex plan review P1: the test app opened one board file for both modes, so a team tip and
        # its note would show in the scripted session's feed, threads and Docs.
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        static, data = make_static(root), root / "data"
        sentinel = "TIPSENTINEL7781"
        text = f"Wedge the {sentinel} block under the caliper first."
        team, tc, tapi = self.build("team", data, static)
        tip = tc.post(
            "/api/board/tips",
            headers={**tapi, "X-Employee-Id": "4417"},
            json={
                "text": text,
                "vehicle": TARN,
                "job": "rear-brake-pads",
                "system": None,
                "idempotency_key": uuid4().hex,
            },
        )
        self.assertEqual(tip.status_code, 200)
        thread = tc.get(f"/api/board/posts/{tip.json()['id']}", headers=tapi).json()
        answer = thread["answers"][0]["id"]
        lead = {**tapi, "X-Employee-Id": "5120"}
        self.assertEqual(
            tc.post(f"/api/board/answers/{answer}/approve", headers=lead).status_code, 200
        )
        noted = tc.post(
            f"/api/board/answers/{answer}/note",
            headers=lead,
            json={
                "target_doc": "rear-brake-pads",
                "confirmed_scope": {
                    "vehicle": TARN,
                    "system": "Brakes",
                    "job": "rear-brake-pads",
                },
            },
        )
        self.assertEqual(noted.status_code, 200)
        self.assertIn(sentinel, tc.get("/api/docs/rear-brake-pads", headers=tapi).text)

        session, sc, sapi = self.build("session", data, static)
        self.assertNotEqual(session.board.path, team.board.path)
        self.assertEqual(session.data_dir, team.data_dir)
        feed = sc.get("/api/board/posts", headers=sapi)
        self.assertEqual(feed.status_code, 200)
        self.assertNotIn(sentinel, feed.text)
        self.assertNotIn("tip", {p["kind"] for p in feed.json()["posts"]})
        read = sc.get(f"/api/board/posts/{tip.json()['id']}", headers=sapi)
        self.assertNotIn(sentinel, read.text)
        for doc in ("rear-brake-pads", "front-brake-pads"):
            self.assertNotIn(sentinel, sc.get(f"/api/docs/{doc}", headers=sapi).text)
        # The seed is the same for both; no tip is seeded.
        self.assertEqual(team.seeded, session.seeded)
        self.assertNotIn("tip", {p["kind"] for p in session.board.list_posts()})


class NeverInTheProduct(unittest.TestCase):
    def test_launchers_do_not_import_it(self):
        code = (
            "import sys, app.web, app.__main__, app.server, app.services, app.pipeline; "
            "bad = [m for m in sys.modules if m == 'app.testing_app' or m.split('.')[0] == 'tests']; "
            "print(bad)"
        )
        out = subprocess.run(
            [sys.executable, "-c", code],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertEqual(out.stdout.strip(), "[]")

    def test_no_app_module_names_it(self):
        for path in (ROOT / "app").glob("*.py"):
            if path.name != "testing_app.py":
                self.assertNotIn("testing_app", path.read_text(), path.name)

    def test_package_excludes_it(self):
        spec = (ROOT / "packaging" / "backend.spec").read_text()
        excludes = spec.split("excludes=[", 1)[1].split("]", 1)[0]
        self.assertIn('"app.testing_app"', excludes)
        self.assertIn('"tests"', excludes)


if __name__ == "__main__":
    unittest.main()
