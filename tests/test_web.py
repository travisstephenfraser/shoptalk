"""The localhost web mode: boundary, launcher, session script, and every route's contract."""

import asyncio
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from pydantic import SecretStr

from app import catalog, contacts, db, glossary, jev, roster, web
from app.board import SqliteBoardStore
from app.config import load_settings
from app.pipeline import Pipeline
from app.schemas import TranscriptionResponse, VoiceStatus
from app.services import RealServices
from app.transcribe import LocalTranscriber, NoSpeech
from app.web_models import RESPONSES
from tests.test_pipeline import (
    BRACKET,
    BRACKET_SENTENCE,
    FRONT_TARN,
    FakeClaude,
    FakeJev,
)
from tests.test_transcribe import wav

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE_ROSTER = ROOT / "roster.example.json"
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "web"
TOKEN = "e" * 64
PORT = 5057
BASE = f"http://127.0.0.1:{PORT}"
API = {"Authorization": f"Bearer {TOKEN}", "X-ShopTalk": "1"}
JORDAN, DANA, CHRIS = "4417", "5120", "3301"
IN_SCRIPT = "what's the torque on the rear caliper bracket bolts"
MISS = "What's the torque on the rear wheel bearing nut?"
TIP = "Back the rear slide pins out by hand first; they strip if you rush them."
CONFLICT = "This draft key was used for another draft."
REPLY = None  # first scripted reply, read from the catalog in setUp
INDEX = (
    "<!doctype html><html><head><title>ShopTalk</title></head>"
    '<body><div id="app"></div><script type="module" src="/assets/app.js"></script>'
    "</body></html>"
)


def make_static(root: Path) -> Path:
    static = root / "static"
    (static / "assets").mkdir(parents=True)
    (static / "index.html").write_text(INDEX)
    (static / "assets" / "app.js").write_text("console.log('shoptalk');")
    return static


def shape(value):
    """The key structure of a JSON value: dict keys recursively, the first item of a list."""
    if isinstance(value, dict):
        return {k: shape(v) for k, v in value.items()}
    if isinstance(value, list):
        return [shape(value[0])] if value else []
    return None


def same_shape(test, got, want, where="$"):
    if isinstance(got, dict) and isinstance(want, dict):
        test.assertEqual(set(got), set(want), f"keys differ at {where}")
        for k in got:
            same_shape(test, got[k], want[k], f"{where}.{k}")
    elif isinstance(got, list) and isinstance(want, list) and got and want:
        same_shape(test, got[0], want[0], f"{where}[0]")


def raw_call(app, method, path, headers, body=b""):
    """One ASGI request with exactly these raw headers (duplicates and hostile paths kept)."""

    async def run():
        sent = []
        messages = [{"type": "http.request", "body": body, "more_body": False}]

        async def receive():
            return messages.pop(0) if messages else {"type": "http.disconnect"}

        async def send(message):
            sent.append(message)

        await app(
            {
                "type": "http",
                "asgi": {"version": "3.0"},
                "http_version": "1.1",
                "method": method,
                "scheme": "http",
                "path": path,
                "raw_path": path.encode(),
                "query_string": b"",
                "root_path": "",
                "headers": [(k.lower().encode(), v.encode()) for k, v in headers],
                "client": ("127.0.0.1", 50000),
                "server": ("127.0.0.1", PORT),
            },
            receive,
            send,
        )
        status = next(m["status"] for m in sent if m["type"] == "http.response.start")
        start = next(m for m in sent if m["type"] == "http.response.start")
        data = b"".join(
            m.get("body", b"") for m in sent if m["type"] == "http.response.body"
        )
        return status, dict(start["headers"]), data

    return asyncio.run(run())


class FakeVoice:
    budget = None

    def __init__(self):
        self.heard = IN_SCRIPT
        self.error = None
        self.calls = 0

    def status(self):
        return VoiceStatus(available=True, model_present=True, reason="ready")

    def transcribe(self, data, *, request_id, cancel):
        self.calls += 1
        if self.error is not None:
            raise self.error
        return TranscriptionResponse(
            request_id=request_id, heard=self.heard, timings_ms={"transcribe": 12.5}
        )


class WebHarness(unittest.TestCase):
    mode = "team"
    configured = True

    def setUp(self):
        global REPLY
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.static = make_static(self.root)
        self.settings = load_settings(environ={}).model_copy(
            update={"session_token": SecretStr(TOKEN)}
        )
        self.j, self.c = FakeJev(), FakeClaude()
        self.j.title, self.j.pick = FRONT_TARN, "5. Fit new pads and torque"
        self.c.cite = BRACKET_SENTENCE
        self.store = SqliteBoardStore(self.root / "board.sqlite3")
        self.pipeline = Pipeline(
            self.settings,
            self.root / "data",
            clients=(lambda: (self.j, self.c)) if self.configured else None,
            board=self.store,
        )
        self.voice = FakeVoice()
        self.services = RealServices(
            self.settings,
            self.root / "data",
            None,
            pipeline=self.pipeline,
            transcriber=self.voice,
        )
        self.roster = roster.load(EXAMPLE_ROSTER)
        self.catalog = catalog.load()
        self.contacts = contacts.load(
            systems=set(db.SYSTEMS), vehicles=set(self.pipeline.vehicles)
        )
        REPLY = self.catalog.board_replies[0].text
        self.app = self.make_app(self.mode)
        self.client = TestClient(self.app, base_url=BASE)
        self.addCleanup(self.client.close)

    def make_app(self, mode):
        return web.create_web_app(
            self.settings,
            self.services,
            self.store,
            self.roster,
            self.catalog,
            self.contacts,
            mode,
            self.static,
            PORT,
        )

    # helpers ---------------------------------------------------------------------------
    def get(self, path, **kw):
        return self.client.get(path, headers={**API, **kw.pop("headers", {})}, **kw)

    def post(self, path, who=None, **kw):
        headers = {
            **API,
            **({"X-Employee-Id": who} if who else {}),
            **kw.pop("headers", {}),
        }
        return self.client.post(path, headers=headers, **kw)

    def ask(self, text, **context):
        return self.post(
            "/api/ask", json={"request_id": str(uuid4()), "text": text, **context}
        )

    def transcribe(self, audio=None, request_id=None):
        return self.post(
            "/api/transcribe",
            data={"request_id": request_id or str(uuid4())},
            files={
                "file": ("q.wav", audio if audio is not None else wav(), "audio/wav")
            },
        )

    def new_post(self, question=MISS, who=JORDAN, key=None, **fields):
        body = {
            "question": question,
            "vehicle": "Tarn sedan",
            "job": None,
            "system": None,
            "idempotency_key": key or uuid4().hex,
            **fields,
        }
        return self.post("/api/board/posts", who=who, json=body)

    def new_tip(self, text=TIP, who=JORDAN, key=None, **fields):
        body = {
            "text": text,
            "vehicle": "Tarn sedan",
            "job": "rear-brake-pads",
            "system": None,
            "idempotency_key": key or uuid4().hex,
            **fields,
        }
        return self.post("/api/board/tips", who=who, json=body)

    def answer_count(self):
        with closing(sqlite3.connect(self.store.path)) as conn:
            return conn.execute("select count(*) from answers").fetchone()[0]

    def fixture(self, name, data):
        RESPONSES[name].model_validate(data)
        want = json.loads((FIXTURES / f"{name}.json").read_text())
        RESPONSES[name].model_validate(want)
        same_shape(self, data, want)

    def logged(self):
        logs = self.pipeline.paths.logs
        if not logs.exists():
            return []
        with closing(sqlite3.connect(logs)) as conn:
            return [
                json.loads(r[0]) for r in conn.execute("select metadata from requests")
            ]

    def log_bytes(self):
        logs = self.pipeline.paths.logs
        return logs.read_bytes() if logs.exists() else b""

    def calls(self):
        return len(self.j.calls) + len(self.c.calls)


# --- boundary --------------------------------------------------------------------------


class BoundaryTests(WebHarness):
    def test_hostile_host_on_html_and_api(self):
        for host in (
            "evil.example:5057",
            "127.0.0.1:9999",
            "127.0.0.1",
            "localhost",
            "[::1]:5057",
            "127.0.0.1:5057.evil.example",
            "",
        ):
            for path in ("/", "/api/health", "/assets/app.js"):
                with self.subTest(host=host, path=path):
                    status, _, body = raw_call(
                        self.app, "GET", path, [("Host", host), *API.items()]
                    )
                    self.assertEqual(status, 400)
                    self.assertNotIn(TOKEN.encode(), body)
                    self.assertNotIn(b"console.log", body)
        # Forwarded headers never stand in for the raw Host, in either direction.
        status, _, body = raw_call(
            self.app,
            "GET",
            "/",
            [("Host", "evil.example"), ("X-Forwarded-Host", f"127.0.0.1:{PORT}")],
        )
        self.assertEqual(status, 400)
        self.assertNotIn(TOKEN.encode(), body)
        status, _, _ = raw_call(
            self.app,
            "GET",
            "/",
            [("Host", f"localhost:{PORT}"), ("X-Forwarded-Host", "evil.example")],
        )
        self.assertEqual(status, 200)
        # A hostile Host is refused before any body is read.
        status, _, _ = raw_call(
            self.app,
            "POST",
            "/api/ask",
            [
                ("Host", "evil.example:5057"),
                *API.items(),
                ("Content-Length", "99999999"),
            ],
        )
        self.assertEqual(status, 400)
        self.assertEqual(self.calls(), 0)

    def test_public_origin_only_when_given(self):
        # The hosted team demo (deploy/vercel_demo.py) is the only caller that names a public
        # origin. Without it the boundary stays localhost-only; with it, only that origin.
        demo_host = "shoptalk-demo.example"
        hosted = web.create_web_app(
            self.settings, self.services, self.store, self.roster, self.catalog,
            self.contacts, "team", self.static, PORT,
            public_origin=f"https://{demo_host}",
        )
        api = list(API.items())
        for app, host, origin, ok in (
            (self.app, demo_host, f"https://{demo_host}", False),
            (hosted, demo_host, f"https://{demo_host}", True),
            (hosted, f"127.0.0.1:{PORT}", f"http://127.0.0.1:{PORT}", False),
            (hosted, demo_host, f"http://{demo_host}", False),
            (hosted, demo_host, "https://evil.example", False),
        ):
            with self.subTest(host=host, origin=origin, hosted=app is hosted):
                status, _, _ = raw_call(
                    app, "GET", "/api/health", [("Host", host), ("Origin", origin), *api]
                )
                self.assertEqual(status == 200, ok, status)
        with self.assertRaises(ValueError):
            web.create_web_app(
                self.settings, self.services, self.store, self.roster, self.catalog,
                self.contacts, "team", self.static, PORT, public_origin="http://plain.example",
            )

    def test_duplicate_host_rejected(self):
        for path in ("/", "/api/health"):
            status, _, body = raw_call(
                self.app,
                "GET",
                path,
                [
                    ("Host", f"127.0.0.1:{PORT}"),
                    ("Host", f"127.0.0.1:{PORT}"),
                    *API.items(),
                ],
            )
            self.assertEqual(status, 400)
            self.assertNotIn(TOKEN.encode(), body)

    def test_token_html_headers(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(f'<meta name="shoptalk-token" content="{TOKEN}">', response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(
            response.headers["content-security-policy"],
            "default-src 'self'; frame-ancestors 'none'",
        )
        self.assertTrue(response.headers["content-type"].startswith("text/html"))
        asset = self.client.get("/assets/app.js")
        self.assertEqual(asset.status_code, 200)
        self.assertNotIn(TOKEN, asset.text)
        # The page needs no token; nothing else outside /api is served.
        for path in ("/index.html", "/favicon.ico", "/assets/", "/assets/missing.js"):
            self.assertEqual(self.client.get(path).status_code, 404, path)
        with self.assertRaises(ValueError):
            (self.static / "index.html").write_text("<html><body>no head</body></html>")
            self.make_app("team")

    def test_api_requires_token_header_origin(self):
        good = {"Authorization": f"Bearer {TOKEN}", "X-ShopTalk": "1"}
        refused = (
            ({}, 401),
            ({"X-ShopTalk": "1"}, 401),
            ({"Authorization": f"Bearer {TOKEN}"}, 401),
            ({**good, "Authorization": "Bearer " + "f" * 64}, 401),
            ({**good, "Authorization": TOKEN}, 401),
            ({**good, "X-ShopTalk": "0"}, 401),
            ({**good, "Origin": "http://evil.example"}, 403),
            ({**good, "Origin": f"http://127.0.0.1:{PORT + 1}"}, 403),
            ({**good, "Origin": f"https://127.0.0.1:{PORT}"}, 403),
            ({**good, "Origin": "null"}, 403),
        )
        for headers, status in refused:
            with self.subTest(headers=headers):
                response = self.client.get("/api/health", headers=headers)
                self.assertEqual(response.status_code, status)
                self.assertEqual(set(response.json()), {"error"})
                self.assertNotIn(TOKEN, response.text)
        for headers in (
            good,
            {**good, "Origin": f"http://127.0.0.1:{PORT}"},
            {**good, "Origin": f"http://localhost:{PORT}"},
        ):
            self.assertEqual(
                self.client.get("/api/health", headers=headers).status_code, 200
            )
        for dupes in (
            [("Authorization", f"Bearer {TOKEN}")] * 2 + [("X-ShopTalk", "1")],
            [("Authorization", f"Bearer {TOKEN}")] + [("X-ShopTalk", "1")] * 2,
            [*good.items(), ("Origin", f"http://127.0.0.1:{PORT}")] * 1
            + [("Origin", f"http://127.0.0.1:{PORT}")],
        ):
            status, _, _ = raw_call(
                self.app, "GET", "/api/health", [("Host", f"127.0.0.1:{PORT}"), *dupes]
            )
            self.assertIn(status, (401, 403))
        # Unknown API paths are behind the same check.
        self.assertEqual(self.client.get("/api/nothing").status_code, 401)
        self.assertEqual(self.get("/api/nothing").status_code, 404)

    def test_no_cors_headers(self):
        preflight = self.client.options(
            "/api/ask",
            headers={
                "Origin": "http://evil.example",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization,x-shoptalk",
            },
        )
        responses = [
            preflight,
            self.get("/api/health"),
            self.get("/api/health", headers={"Origin": f"http://127.0.0.1:{PORT}"}),
            self.client.get("/"),
        ]
        for response in responses:
            self.assertFalse(
                [h for h in response.headers if h.lower().startswith("access-control-")]
            )
        self.assertNotEqual(preflight.status_code, 200)

    def test_unauthenticated_multipart_rejected_before_parse(self):
        with patch("app.server.MemoryMultipartParser.parse") as parse:
            response = self.client.post(
                "/api/transcribe",
                headers={"X-ShopTalk": "1"},
                data={"request_id": str(uuid4())},
                files={"file": ("q.wav", wav(), "audio/wav")},
            )
        self.assertEqual(response.status_code, 401)
        parse.assert_not_called()
        self.assertEqual(self.voice.calls, 0)

    def test_two_second_wav_accepted(self):
        audio = wav(samples=b"\x00\x40" * 32000)
        self.assertEqual(len(audio), 64044)
        response = self.transcribe(audio)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["no_speech"], False)
        self.assertEqual(response.json()["heard"], IN_SCRIPT)
        self.fixture("transcribe", response.json())

    def test_oversized_stream_413(self):
        response = self.client.post(
            "/api/ask",
            headers={**API, "Content-Type": "application/json"},
            content=iter([b"x" * 20000] * 4),
        )
        self.assertEqual(response.status_code, 413)
        response = self.client.post(
            "/api/transcribe",
            headers={**API, "Content-Type": "multipart/form-data; boundary=x"},
            content=iter([b"x" * 1048576] * 3),
        )
        self.assertEqual(response.status_code, 413)
        response = self.post(
            "/api/transcribe",
            data={"request_id": str(uuid4())},
            files={"file": ("q.wav", b"x" * 2097153, "audio/wav")},
        )
        self.assertEqual(response.status_code, 413)
        self.assertEqual(self.voice.calls, 0)
        self.assertEqual(self.calls(), 0)


# --- launcher --------------------------------------------------------------------------


class LauncherTests(unittest.TestCase):
    SENTINEL = "SENTINELKEY4471"

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.static = make_static(self.root)
        self.settings = self.root / "settings.env"
        self.settings.write_text(f"TYPESAFE_API_KEY={self.SENTINEL}\n")
        self.settings.chmod(0o600)
        (self.static / "secret.txt").write_text(self.SENTINEL)
        (self.static / "assets" / "escape.txt").symlink_to(self.settings)

    def argv(self, **over):
        values = {
            "--mode": "team",
            "--data-dir": str(self.root / "data"),
            "--settings": str(self.settings),
            "--roster": str(EXAMPLE_ROSTER),
            "--static": str(self.static),
            **over,
        }
        out = []
        for k, v in values.items():
            if v is not None:
                out += [k, v]
        return out

    def launch(self, environ=None, **over):
        args = web.parse_args(self.argv(**over))
        built = web.launch(args, environ if environ is not None else {})
        self.addCleanup(built.services.close)
        return built

    def test_relative_or_nested_paths_refused(self):
        nested_settings = self.static / "settings.env"
        nested_settings.write_text("")
        nested_settings.chmod(0o600)
        nested_roster = self.static / "roster.json"
        nested_roster.write_text(EXAMPLE_ROSTER.read_text())
        loose = self.root / "loose.env"
        loose.write_text("")
        loose.chmod(0o644)
        no_index = self.root / "empty-static"
        no_index.mkdir()
        bad = (
            {"--data-dir": "data"},
            {"--settings": "settings.env"},
            {"--roster": "roster.example.json"},
            {"--static": "web/dist"},
            {"--model-path": "models/ggml-base.en.bin"},
            {"--settings": str(nested_settings)},
            {"--roster": str(nested_roster)},
            {"--data-dir": str(self.static / "data")},
            {"--data-dir": str(self.static)},
            {"--model-path": str(self.static / "assets" / "model.bin")},
            {"--settings": str(loose)},
            {"--settings": str(self.root / "missing.env")},
            {"--static": str(no_index)},
            {"--static": str(self.root / "assets-dot" / ".." / "static")},
        )
        for over in bad:
            with self.subTest(over=over):
                with self.assertRaises((ValueError, OSError, SystemExit)):
                    self.launch(**over)
        for argv in (["--mode", "demo"], ["--port", "0"], ["--port", "70000"]):
            with self.subTest(argv=argv), self.assertRaises(SystemExit):
                web.parse_args(self.argv() + argv)
        built = self.launch()
        self.assertEqual(built.port, 5057)
        self.assertEqual(built.mode, "team")

    def test_settings_sentinel_never_served(self):
        environ = {
            "TYPESAFE_API_KEY": "inherited-key",
            "ANTHROPIC_API_KEY": "inherited-key",
            "OPENROUTER_API_KEY": "inherited-key",
            "JEV_PROVIDER": "openrouter",
            "ANTHROPIC_BASE_URL": "http://evil.example",
            "HOME": "/Users/x",
        }
        built = self.launch(environ)
        # Inherited provider variables are cleared; only the settings file counts.
        self.assertEqual(set(environ), {"HOME"})
        self.assertEqual(
            built.settings.typesafe_api_key.get_secret_value(), self.SENTINEL
        )
        self.assertEqual(built.settings.jev_provider, "typesafe")
        token = built.settings.session_token.get_secret_value()
        self.assertEqual(len(token), 64)
        host = [("Host", f"127.0.0.1:{built.port}")]
        api = [("Authorization", f"Bearer {token}"), ("X-ShopTalk", "1")]
        paths = (
            "/",
            "/settings.env",
            "/secret.txt",
            "/index.html",
            "/assets/escape.txt",
            "/assets/../settings.env",
            "/assets/../../settings.env",
            "/assets/../secret.txt",
            "/assets/%2e%2e/secret.txt",
            "/assets//..//secret.txt",
            "/../settings.env",
            "/assets/" + str(self.settings),
            "/api/health",
            "/api/mode",
        )
        for path in paths:
            for headers in (host, host + api):
                with self.subTest(path=path, auth=bool(headers is not host)):
                    status, _, body = raw_call(built.app, "GET", path, headers)
                    self.assertNotIn(self.SENTINEL.encode(), body)
                    if path not in ("/", "/api/health", "/api/mode"):
                        self.assertIn(status, (400, 401, 404))

    def test_session_mode_needs_the_catalog_roster(self):
        other = self.root / "other-roster.json"
        other.write_text(
            json.dumps(
                [{"id": "1", "name": "Real Person", "role": "lead", "bay": "Bay 9"}]
            )
        )
        with self.assertRaises(ValueError):
            self.launch(**{"--mode": "session", "--roster": str(other)})
        built = self.launch(**{"--mode": "session"})
        self.assertEqual(built.mode, "session")

    def test_session_board_never_sees_team_records(self):
        # Codex backend review P1: both modes opened one board file, so a session inherited team
        # posts, replies and notes and could republish a team reply as a Docs note.
        team = self.launch()
        post = team.board.create_post(
            roster.Employee("e1", "Team Person", "technician", "Bay 1"),
            "TEAMSENTINEL how tight are the hub nuts",
            "low",
            True,
            None,
            None,
            None,
            "key-team",
        )
        session = self.launch(**{"--mode": "session"})
        self.assertEqual(session.board.list_posts(), [])
        self.assertIs(session.services.pipeline.board, session.board)
        self.assertNotEqual(session.board.path, team.board.path)
        again = self.launch()
        self.assertEqual([p["id"] for p in again.board.list_posts()], [post["id"]])


# --- session script --------------------------------------------------------------------


class SessionTests(WebHarness):
    mode = "session"

    def assert_refused(self, response, raw_text):
        self.assertEqual(response.status_code, 422)
        self.assertEqual(
            response.json(),
            {
                "error": {
                    "code": "invalid_input",
                    "message": "Say or choose a scripted line.",
                    "detail": "not_in_script",
                }
            },
        )
        self.fixture("error-not-in-script", response.json())
        self.assertEqual(self.calls(), 0)
        self.assertNotIn(raw_text.encode(), self.log_bytes())
        self.assertNotIn(raw_text, response.text)

    def test_session_mode_lists_the_roster(self):
        response = self.get("/api/roster")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [p["id"] for p in response.json()["roster"]], [p.id for p in self.roster]
        )

    def test_session_rejects_typed_out_of_script(self):
        text = "what's the torque on the front caliper bracket bolts"
        self.assert_refused(self.ask(text), text)
        self.assertEqual(self.store.list_posts(), [])
        self.assertEqual(
            [(r["operation"], r["verdict"], r["reasons"]) for r in self.logged()],
            [("ask", "ERROR", ["not_in_script"])],
        )

    def test_session_rejects_transcribed_out_of_script(self):
        self.voice.heard = "so what torque do these wheel studs want then"
        self.assert_refused(self.transcribe(), self.voice.heard)
        self.assertEqual(self.store.list_posts(), [])

    def test_session_folds_whisper_punctuation_and_whats(self):
        # The rule app/catalog.py shares with the device: a period, comma or "what is" for
        # "what's" still names the scripted line; another line's words still do not.
        off = "what is the torque on the front caliper bracket bolts."
        self.assert_refused(self.ask(off), off)
        for text in (
            "What is the torque on the rear caliper bracket bolts.",
            "what's the torque, on the rear caliper bracket bolts!",
        ):
            with self.subTest(text=text):
                response = self.ask(text, vehicle="Tarn sedan")
                self.assertEqual(response.status_code, 200)
                # The approved line, never the input that matched it.
                self.assertEqual(response.json()["heard"], IN_SCRIPT)
        self.voice.heard = "What is the torque on the rear caliper bracket bolts."
        heard = self.transcribe()
        self.assertEqual(heard.status_code, 200)
        self.assertEqual(heard.json()["heard"], IN_SCRIPT)

    def test_session_uses_the_catalog_text_never_the_input(self):
        # Codex frontend review P0: the server matched a folded key, then sent the raw input to
        # the models, the board and the transcript. Now the approved catalog text goes everywhere.
        ask_line = self.catalog.questions[0]
        raw = "WHAT'S the torque, on the rear caliper   bracket bolts!"
        self.assertNotEqual(raw, ask_line.text)
        with patch.object(self.services, "ask", wraps=self.services.ask) as ask:
            response = self.ask(raw, vehicle="Tarn sedan")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ask.call_args.args[0], ask_line.text)
        self.assertEqual(response.json()["heard"], ask_line.text)
        self.assertNotIn(raw, json.dumps(self.j.calls) + json.dumps(self.c.calls))

        post_line = self.catalog.board_questions[0]
        said = post_line.variants[0]
        self.assertNotEqual(said, post_line.text)
        with patch.object(
            self.services, "classify_severity", wraps=self.services.classify_severity
        ) as classify:
            post = self.new_post(said)
        self.assertEqual(post.status_code, 200)
        self.assertEqual(classify.call_args.args[0], post_line.text)
        self.assertEqual(post.json()["question"], post_line.text)
        self.assertEqual(self.store.get_post(post.json()["id"])["question"], post_line.text)

        reply_line = next(line for line in self.catalog.board_replies if line.variants)
        answer = self.post(
            f"/api/board/posts/{post.json()['id']}/answers",
            who=CHRIS,
            json={"text": reply_line.variants[0]},
        )
        self.assertEqual(answer.status_code, 200)
        self.assertEqual(answer.json()["text"], reply_line.text)
        stored = self.store.get_post(post.json()["id"])["answers"]
        self.assertEqual([a["text"] for a in stored], [reply_line.text])

        self.voice.heard = "What is the torque on the rear caliper bracket bolts."
        heard = self.transcribe()
        self.assertEqual(heard.status_code, 200)
        self.assertEqual(heard.json()["heard"], ask_line.text)

    def test_session_refuses_characters_outside_the_transcription_rules(self):
        # The fold used to turn any other character into a space, so whole words in another
        # script or a symbol vanished and the rest still matched.
        for text in (
            IN_SCRIPT + " \u043f\u043e\u0436\u0430\u043b\u0443\u0439\u0441\u0442\u0430",
            IN_SCRIPT + " \U0001f527",
            IN_SCRIPT.replace("rear", "rear \u00e9"),
            IN_SCRIPT + " <b>",
        ):
            with self.subTest(text=text):
                self.assert_refused(self.ask(text, vehicle="Tarn sedan"), text)
        self.voice.heard = IN_SCRIPT + " \u00e9"
        self.assert_refused(self.transcribe(), self.voice.heard)

    def test_session_rejects_edited_board_question(self):
        text = "What's the torque on the rear wheel bearing nut on my own car?"
        self.assert_refused(self.new_post(text), text)
        self.assertEqual(self.store.list_posts(), [])

    def test_session_refuses_tips(self):
        # Session mode accepts only scripted lines; a tip is never one, even with scripted words.
        text = self.catalog.board_questions[0].text
        with (
            patch.object(
                self.services, "classify_severity", side_effect=AssertionError("severity")
            ),
            patch("app.config.make_jev_client", side_effect=AssertionError("jev client")),
            patch("app.services.make_jev_client", side_effect=AssertionError("jev client")),
        ):
            for who in (JORDAN, None):
                with self.subTest(who=who):
                    self.assert_refused(self.new_tip(text, who=who), text)
        self.assertEqual(self.store.list_posts(), [])
        self.assertEqual(self.answer_count(), 0)
        self.assertEqual(self.logged(), [])

    def test_session_rejects_board_reply(self):
        post = self.new_post(MISS).json()
        self.j.calls.clear()
        text = "I think it's about 150 ft-lb, but check"
        response = self.post(
            f"/api/board/posts/{post['id']}/answers", who=CHRIS, json={"text": text}
        )
        self.assert_refused(response, text)
        self.assertEqual(self.store.get_post(post["id"])["answers"], [])

    def test_session_accepts_catalog_line_and_reaches_route(self):
        for text in (
            IN_SCRIPT,
            "WHAT'S the torque on the rear caliper   bracket bolts",
            "What's the torque on the rear caliper bracket bolts?",
        ):
            with self.subTest(text=text):
                before = len(self.j.calls)
                response = self.ask(text, vehicle="Tarn sedan")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["heard"], IN_SCRIPT)
                self.assertGreater(len(self.j.calls), before)
        self.assertEqual(self.transcribe().status_code, 200)
        post = self.new_post(MISS)
        self.assertEqual(post.status_code, 200)
        edited = self.catalog.board_questions[1].text
        self.assertEqual(self.new_post(edited).status_code, 200)
        answer = self.post(
            f"/api/board/posts/{post.json()['id']}/answers",
            who=CHRIS,
            json={"text": REPLY},
        )
        self.assertEqual(answer.status_code, 200)
        self.assertEqual(self.get("/api/mode").json(), {"mode": "session"})
        script = self.get("/api/script")
        self.assertEqual(script.status_code, 200)
        self.fixture("script", script.json())
        self.assertIn(IN_SCRIPT, [q["text"] for q in script.json()["questions"]])
        replies = {r["id"]: r for r in script.json()["board_replies"]}
        self.assertEqual(
            replies["r-not-in-docs"]["variants"],
            ["It's not in our documents. Ask the shop foreman before you start."],
        )

    def test_team_mode_accepts_free_text(self):
        team = TestClient(self.make_app("team"), base_url=BASE)
        self.addCleanup(team.close)
        free = "what's the torque on the front caliper bracket bolts on my car"
        response = team.post(
            "/api/ask", headers=API, json={"request_id": str(uuid4()), "text": free}
        )
        self.assertEqual(response.status_code, 200)
        self.voice.heard = "anything at all"
        heard = team.post(
            "/api/transcribe",
            headers=API,
            data={"request_id": str(uuid4())},
            files={"file": ("q.wav", wav(), "audio/wav")},
        )
        self.assertEqual(heard.json()["heard"], "anything at all")
        post = team.post(
            "/api/board/posts",
            headers={**API, "X-Employee-Id": JORDAN},
            json={
                "question": free,
                "vehicle": None,
                "job": None,
                "system": None,
                "idempotency_key": "k1",
            },
        )
        self.assertEqual(post.status_code, 200)
        reply = team.post(
            f"/api/board/posts/{post.json()['id']}/answers",
            headers={**API, "X-Employee-Id": CHRIS},
            json={"text": "free reply"},
        )
        self.assertEqual(reply.status_code, 200)
        self.assertEqual(team.get("/api/mode", headers=API).json(), {"mode": "team"})
        self.assertEqual(team.get("/api/script", headers=API).status_code, 404)


# --- transcription route ---------------------------------------------------------------


class TranscribeRouteTests(WebHarness):
    def test_no_speech_is_200_only_for_no_speech(self):
        self.voice.error = NoSpeech("Audio is silent; enter or upload a question.")
        response = self.transcribe()
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual((body["heard"], body["no_speech"]), ("", True))
        self.assertEqual(set(body), {"request_id", "heard", "no_speech", "timings_ms"})
        self.fixture("transcribe-no-speech", body)
        self.assertEqual(self.calls(), 0)

    def test_real_adapter_no_speech_and_invalid_input(self):
        model_path = self.root / "base.en.bin"
        model_path.write_bytes(b"test-model")

        class Model:
            heard = "[BLANK_AUDIO]"

            def transcribe(self, pcm, *, abort_callback):
                return [type("Segment", (), {"text": Model.heard})()]

        self.services.voice = LocalTranscriber(
            model_path, model_factory=lambda p: Model()
        )
        self.assertTrue(self.transcribe().json()["no_speech"])
        self.assertTrue(
            self.transcribe(wav(samples=b"\0\0" * 16000)).json()["no_speech"]
        )
        corrupt = self.transcribe(b"RIFFjunk")
        self.assertEqual(corrupt.status_code, 422)
        self.assertEqual(corrupt.json()["error"]["code"], "invalid_input")
        Model.heard = "torque " * 700
        self.assertEqual(self.transcribe().status_code, 422)
        verdicts = [r["verdict"] for r in self.logged()]
        self.assertEqual(verdicts, ["NO_SPEECH", "NO_SPEECH", "ERROR", "ERROR"])

    def test_cancel_route(self):
        response = self.post("/api/cancel", json={"request_id": str(uuid4())})
        self.assertEqual(response.status_code, 200)
        self.fixture("cancel", response.json())


# --- routes ----------------------------------------------------------------------------


class RouteTests(WebHarness):
    def test_reads_health_mode_vehicles_vocabulary(self):
        for path, name in (
            ("/api/health", "health"),
            ("/api/mode", "mode"),
            ("/api/vehicles", "vehicles"),
            ("/api/vocabulary", "vocabulary"),
        ):
            response = self.get(path)
            self.assertEqual(response.status_code, 200, path)
            self.fixture(name, response.json())
        self.assertEqual(
            self.get("/api/vehicles").json(),
            {"vehicles": ["Larch pickup", "Tarn sedan"]},
        )
        parts = self.get("/api/vocabulary").json()["parts"]
        self.assertIn("caliper", parts)
        self.assertNotIn("tarn", parts)
        self.assertEqual(parts, sorted(parts))

    def test_route_forwards_vehicle_and_job(self):
        with (
            patch.object(self.services, "ask", wraps=self.services.ask) as service,
            patch.object(self.pipeline, "ask", wraps=self.pipeline.ask) as pipeline,
        ):
            response = self.ask(BRACKET, vehicle="Tarn sedan", job="front-brake-pads")
        self.assertEqual(response.status_code, 200)
        for spy in (service, pipeline):
            kwargs = spy.call_args.kwargs
            self.assertEqual(
                (kwargs["vehicle"], kwargs["job"]), ("Tarn sedan", "front-brake-pads")
            )
        body = response.json()
        self.assertEqual(
            (body["vehicle"], body["job"]), ("Tarn sedan", "front-brake-pads")
        )
        self.assertEqual(body["verdict"], "PASS")
        self.fixture("ask-pass", body)
        self.fixture("ask-candidates", self.ask(BRACKET).json())
        bad = self.ask(BRACKET, vehicle="Zephyr van")
        self.assertEqual(bad.status_code, 422)

    def test_contacts_filter_by_vehicle_and_system(self):
        shop = [
            "ridgeline-parts",
            "harbor-tow",
            "keystone-tool-repair",
            "clearwater-waste",
            "shop-safety-line",
        ]
        tarn, larch = "northgate-brake-machine", "larch-truck-parts"

        def ids(**params):
            response = self.get("/api/contacts", params=params)
            self.assertEqual(response.status_code, 200, params)
            self.assertIs(response.json()["synthetic"], True)
            return [c["id"] for c in response.json()["contacts"]]

        everything = self.get("/api/contacts")
        self.fixture("contacts", everything.json())
        self.assertEqual(ids(), shop + [tarn, larch])
        self.assertEqual(ids(vehicle="Tarn sedan"), shop + [tarn])
        self.assertEqual(ids(vehicle="Larch pickup"), shop + [larch])
        self.assertEqual(
            ids(system="Brakes"), ["ridgeline-parts", "harbor-tow", tarn, larch]
        )
        self.assertEqual(
            ids(system="Brakes", vehicle="Larch pickup"),
            ["ridgeline-parts", "harbor-tow", larch],
        )
        for params in ({"vehicle": "Zephyr van"}, {"system": "Plumbing"}):
            response = self.get("/api/contacts", params=params)
            self.assertEqual(response.status_code, 422, params)
            self.assertEqual(response.json()["error"]["code"], "invalid_input")

    def test_contacts_never_reach_ask(self):
        sentinel = "CONTACTSENTINEL Parts"
        path = self.root / "sentinel-contacts.json"
        path.write_text(
            json.dumps(
                {
                    "version": "contacts-v1",
                    "note": "SYNTHETIC. Invented.",
                    "contacts": [
                        {
                            "id": "sentinel",
                            "name": sentinel,
                            "kind": "Parts supplier",
                            "phone": "555-0150",
                            "hours": "7-5",
                            "systems": ["Brakes"],
                            "vehicle": "all vehicles",
                            "owner": "Dana M.",
                            "note": "Invented.",
                        }
                    ],
                }
            )
        )
        self.contacts = contacts.load(
            path, systems=set(db.SYSTEMS), vehicles=set(self.pipeline.vehicles)
        )
        self.client = TestClient(self.make_app("team"), base_url=BASE)
        self.addCleanup(self.client.close)
        self.assertIn(sentinel, self.get("/api/contacts").text)
        response = self.ask(BRACKET, vehicle="Tarn sedan")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["verdict"], "PASS")
        self.assertTrue(self.j.calls)
        self.assertEqual(len(self.c.calls), 1)
        for seen in (
            json.dumps(self.j.calls, default=str),
            json.dumps(self.c.calls, default=str),
            self.log_bytes().decode("utf-8", "replace"),
        ):
            self.assertNotIn(sentinel, seen)

    def test_post_severity_set_server_side(self):
        sent = self.new_post(severity="low")
        self.assertEqual(sent.status_code, 422)
        self.assertEqual(self.store.list_posts(), [])
        self.assertEqual(self.j.calls, [])
        for severity, invalid, want in (
            ("high", False, ("high", True)),
            ("low", False, ("low", True)),
            ("low", True, ("high", False)),
        ):
            with self.subTest(severity=severity, invalid=invalid):
                self.j.severity, self.j.invalid = severity, invalid
                self.j.calls.clear()
                response = self.new_post()
                self.assertEqual(response.status_code, 200)
                body = response.json()
                self.assertEqual((body["severity"], body["severity_classified"]), want)
                request = self.j.calls[0]
                self.assertEqual(list(request["questions"]), ["severity"])
                self.assertEqual(request["state"], MISS)
                self.fixture("post", body)
        rows = [r for r in self.logged() if r["operation"] == "severity"]
        self.assertEqual(
            [r["verdict"] for r in rows], ["CLASSIFIED", "CLASSIFIED", "ERROR"]
        )
        self.assertTrue(all(r["usage"] for r in rows))

    def test_post_scope_from_job(self):
        response = self.new_post(job="front-brake-pads")
        self.assertEqual(response.json()["system"], "Brakes")
        self.assertEqual(
            self.new_post(job="front-brake-pads", system="Electrical").status_code, 422
        )
        self.assertEqual(self.new_post(vehicle="Zephyr van").status_code, 422)
        self.assertEqual(self.new_post(job="../corpus/x").status_code, 422)
        self.assertEqual(self.new_post(system="Engines").status_code, 422)

    def test_post_idempotent_per_author(self):
        first = self.new_post(key="draft-1").json()
        again = self.new_post(key="draft-1").json()
        self.assertEqual(first["id"], again["id"])
        self.assertEqual(len(self.j.calls), 1)
        other = self.new_post(key="draft-1", who=CHRIS).json()
        self.assertNotEqual(other["id"], first["id"])
        changed = self.new_post("What's the torque for the spark plugs?", key="draft-1")
        self.assertEqual(changed.status_code, 409)
        self.assertEqual(len(self.store.list_posts()), 2)

    def test_post_route_conflicts_on_scope(self):
        # Codex backend review P2: a retry compared only the question, so the same key with a
        # changed vehicle returned 200 and the original vehicle.
        first = self.new_post(key="draft-s")
        self.assertEqual(first.status_code, 200)
        paid = len(self.j.calls)
        for change in (
            {"vehicle": "Larch pickup"},
            {"vehicle": None},
            {"job": "front-brake-pads"},
            {"system": "Brakes"},
        ):
            with self.subTest(change=change):
                response = self.new_post(key="draft-s", **change)
                self.assertEqual(response.status_code, 409)
                self.assertEqual(
                    response.json(),
                    {"error": {"code": "invalid_input", "message": CONFLICT}},
                )
        # Across kinds, both ways, and never with a severity call first.
        tip = self.new_tip(MISS, key="draft-t", job=None)
        self.assertEqual(tip.status_code, 200)
        self.assertEqual(self.new_post(MISS, key="draft-t").status_code, 409)
        self.assertEqual(self.new_tip(MISS, key="draft-s", job=None).status_code, 409)
        self.assertEqual(len(self.j.calls), paid)
        # Same text in another case and spacing is the same draft.
        again = self.new_post("  what's the TORQUE on the rear wheel bearing   nut?", key="draft-s")
        self.assertEqual(again.json()["id"], first.json()["id"])
        self.assertEqual(len(self.j.calls), paid)
        # A replay that slips past the pre-check is still refused inside the write.
        with patch.object(self.store, "post_for_key", return_value=None):
            raced = self.new_post(key="draft-s", vehicle="Larch pickup")
        self.assertEqual(raced.status_code, 409)
        self.assertEqual(raced.json()["error"]["message"], CONFLICT)
        self.assertEqual(len(self.store.list_posts()), 2)
        self.assertEqual(self.store.get_post(first.json()["id"])["vehicle"], "Tarn sedan")

    def test_tip_note_stays_out_of_ask_and_search(self):
        sentinel = "TIPSENTINEL"
        text = f"Wedge the {sentinel} block under the caliper before the slide pins come out."
        # The tip and its note sit on the job the BRACKET Ask quotes from, so a leak of the note
        # into that chunk's passage would reach the Jev payload this test reads.
        tip = self.new_tip(text, job="front-brake-pads")
        self.assertEqual(tip.status_code, 200)
        self.assertEqual((tip.json()["job"], tip.json()["system"]), ("front-brake-pads", "Brakes"))
        thread = self.get(f"/api/board/posts/{tip.json()['id']}").json()
        self.assertEqual(thread["kind"], "tip")
        [own] = thread["answers"]
        self.assertEqual((own["author"]["id"], own["text"]), (JORDAN, text))
        self.assertEqual(
            self.post(f"/api/board/answers/{own['id']}/approve", who=DANA).status_code, 200
        )
        scope = {"vehicle": "Tarn sedan", "system": "Brakes", "job": "front-brake-pads"}
        note = self.post(
            f"/api/board/answers/{own['id']}/note",
            who=DANA,
            json={"target_doc": "front-brake-pads", "confirmed_scope": scope},
        )
        self.assertEqual(note.status_code, 200)
        self.fixture("thread", self.get(f"/api/board/posts/{tip.json()['id']}").json())
        detail = self.get("/api/docs/front-brake-pads").json()
        self.assertEqual([n["text"] for n in detail["notes"]], [text])
        found = self.get("/api/search", params={"q": sentinel})
        self.assertEqual(found.status_code, 200)
        self.assertNotIn(
            sentinel, json.dumps([found.json()["results"], found.json()["related"]])
        )
        self.j.calls.clear()
        self.c.calls.clear()
        response = self.ask(BRACKET, vehicle="Tarn sedan")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["verdict"], "PASS")
        self.assertTrue(self.j.calls)
        self.assertEqual(len(self.c.calls), 1)
        self.assertNotIn(sentinel, BRACKET)
        # The Ask must have shown Jev the noted job's passages, or the checks below prove nothing.
        # Jev sees passages under hashed tags, never chunk ids, so the noted job is matched by each
        # passage's header line (vehicle | title | section), which a leaked note would not change.
        noted = {
            jev.passage_text({**c, "body": ""})
            for c in self.pipeline.chunks
            if c["doc"] == "front-brake-pads"
        }
        shown = self.j.calls[0]["state"]["passages"].values()
        self.assertTrue(noted & {p.split("\n", 1)[0] + "\n" for p in shown})
        for seen in (
            response.text,
            json.dumps(self.j.calls, default=str),
            json.dumps(self.c.calls, default=str),
            self.log_bytes().decode("utf-8", "replace"),
        ):
            self.assertNotIn(sentinel, seen)

    def test_technician_approve_403(self):
        post = self.new_post(job="front-brake-pads").json()
        answer = self.post(
            f"/api/board/posts/{post['id']}/answers",
            who=CHRIS,
            json={"text": "a reply"},
        ).json()
        self.fixture("answer", answer)
        scope = {"vehicle": "Tarn sedan", "system": "Brakes", "job": "front-brake-pads"}
        for path, body in (
            (f"/api/board/answers/{answer['id']}/approve", None),
            (
                f"/api/board/answers/{answer['id']}/note",
                {"target_doc": "front-brake-pads", "confirmed_scope": scope},
            ),
        ):
            response = self.post(path, who=JORDAN, json=body)
            self.assertEqual(response.status_code, 403, path)
            self.assertEqual(response.json()["error"]["code"], "unauthorized")
        approved = self.post(f"/api/board/answers/{answer['id']}/approve", who=DANA)
        self.assertEqual(approved.status_code, 200)
        self.fixture("approve", approved.json())
        note = self.post(
            f"/api/board/answers/{answer['id']}/note",
            who=DANA,
            json={"target_doc": "front-brake-pads", "confirmed_scope": scope},
        ).json()
        removed = self.client.delete(
            f"/api/board/notes/{note['note_id']}",
            headers={**API, "X-Employee-Id": JORDAN},
        )
        self.assertEqual(removed.status_code, 403)
        self.assertEqual(
            self.post("/api/board/answers/99999/approve", who=DANA).status_code, 404
        )

    def test_unknown_employee_401(self):
        for headers in ({}, {"X-Employee-Id": "9999"}, {"X-Employee-Id": ""}):
            response = self.post(
                "/api/board/posts",
                headers=headers,
                json={
                    "question": MISS,
                    "vehicle": None,
                    "job": None,
                    "system": None,
                    "idempotency_key": "k",
                },
            )
            self.assertEqual(response.status_code, 401)
            self.assertEqual(response.json()["error"]["code"], "unauthorized")
        status, _, _ = raw_call(
            self.app,
            "POST",
            "/api/board/answers/1/vote",
            [
                ("Host", f"127.0.0.1:{PORT}"),
                *API.items(),
                ("X-Employee-Id", JORDAN),
                ("X-Employee-Id", DANA),
            ],
        )
        self.assertEqual(status, 401)
        self.assertEqual(self.j.calls, [])
        self.assertEqual(self.store.list_posts(), [])
        self.assertEqual(self.post("/api/signin", json={"id": "9999"}).status_code, 401)
        signin = self.post("/api/signin", json={"id": JORDAN})
        self.assertEqual(
            signin.json(),
            {"id": JORDAN, "name": "Jordan R.", "role": "technician", "bay": "Bay 3"},
        )
        self.fixture("signin", signin.json())

    def test_roster_lists_the_fictional_people(self):
        response = self.get("/api/roster")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "roster": [
                    {"id": p.id, "name": p.name, "role": p.role, "bay": p.bay}
                    for p in self.roster
                ]
            },
        )
        self.fixture("roster", response.json())
        # Reading the roster needs the page token like every other route, but no employee.
        self.assertEqual(self.client.get("/api/roster").status_code, 401)

    def test_feed_thread_and_vote(self):
        post = self.new_post(job="front-brake-pads").json()
        a1 = self.post(
            f"/api/board/posts/{post['id']}/answers", who=CHRIS, json={"text": "first"}
        ).json()
        a2 = self.post(
            f"/api/board/posts/{post['id']}/answers", who=DANA, json={"text": "second"}
        ).json()
        vote = self.post(f"/api/board/answers/{a1['id']}/vote", who=JORDAN)
        self.assertEqual(vote.json(), {"answer_id": a1["id"], "votes": 1})
        self.fixture("vote", vote.json())
        self.post(f"/api/board/answers/{a2['id']}/approve", who=DANA)
        thread = self.get(f"/api/board/posts/{post['id']}").json()
        self.fixture("thread", thread)
        self.assertEqual([a["id"] for a in thread["answers"]], [a2["id"], a1["id"]])
        self.assertEqual(
            thread["answers"][0]["author"],
            {"id": DANA, "name": "Dana M.", "role": "lead"},
        )
        self.assertEqual(thread["author"]["role"], "technician")
        feed = self.get("/api/board/posts", params={"status": "approved"}).json()
        self.fixture("posts", feed)
        self.assertEqual(feed["posts"][0]["answer_count"], 2)
        self.assertEqual(
            feed["posts"][0]["latest_answer_at"], thread["answers"][0]["created_at"]
        )
        self.assertTrue(feed["posts"][0]["approved"])
        self.assertEqual(
            self.get("/api/board/posts", params={"status": "open"}).json(),
            {"posts": []},
        )
        mine = self.get(
            "/api/board/posts",
            params={"author_id": JORDAN, "system": "Brakes", "vehicle": "Tarn sedan"},
        )
        self.assertEqual(len(mine.json()["posts"]), 1)
        for params in (
            {"status": "closed"},
            {"system": "Engines"},
            {"vehicle": "Zephyr van"},
        ):
            self.assertEqual(
                self.get("/api/board/posts", params=params).status_code, 422
            )
        self.assertEqual(self.get("/api/board/posts/99999").status_code, 404)
        self.assertEqual(
            self.post(
                "/api/board/posts/99999/answers", who=CHRIS, json={"text": "x"}
            ).status_code,
            404,
        )

    def test_docs_routes(self):
        listed = self.get("/api/docs").json()
        self.fixture("docs", listed)
        self.assertEqual(len(listed["documents"]), 16)
        larch = self.get(
            "/api/docs", params={"vehicle": "Larch pickup", "system": "Brakes"}
        ).json()
        self.assertTrue(larch["documents"])
        self.assertTrue(
            all(
                d["vehicle"] in ("Larch pickup", "all vehicles")
                for d in larch["documents"]
            )
        )
        self.assertTrue(all(d["system"] == "Brakes" for d in larch["documents"]))
        for params in ({"system": "Engines"}, {"vehicle": "Zephyr van"}):
            self.assertEqual(self.get("/api/docs", params=params).status_code, 422)
        doc = self.get("/api/docs/front-brake-pads").json()
        self.fixture(
            "doc", {**doc, "notes": [json.loads((FIXTURES / "note.json").read_text())]}
        )
        self.assertEqual(doc["system"], "Brakes")
        self.assertTrue(doc["synthetic"])
        self.assertEqual(
            [s["chunk_id"] for s in doc["sections"]],
            [f"front-brake-pads#{i}" for i in range(1, len(doc["sections"]) + 1)],
        )
        self.assertEqual(self.get("/api/docs/no-such-doc").status_code, 404)

    def test_search_shape(self):
        response = self.get("/api/search", params={"q": "caliper bracket bolts"})
        body = response.json()
        self.fixture("search", body)
        self.assertFalse(body["nothing_matched"])
        chunks = {c["id"]: c for c in self.pipeline.chunks}
        for hit in body["results"]:
            text = " ".join(
                chunks[hit["chunk_id"]][k] for k in ("title", "section", "body")
            ).lower()
            for word in ("caliper", "bracket", "bolt"):
                self.assertIn(word, text, hit["chunk_id"])
        self.assertLessEqual(len(body["related"]), 5)
        self.assertFalse(
            {h["chunk_id"] for h in body["related"]}
            & {h["chunk_id"] for h in body["results"]}
        )
        miss = self.get("/api/search", params={"q": "caliper zeppelin"}).json()
        self.assertEqual(miss["results"], [])
        self.assertTrue(miss["nothing_matched"])
        self.assertTrue(miss["related"])
        larch = self.get(
            "/api/search", params={"q": "caliper bracket", "vehicle": "Larch pickup"}
        ).json()
        self.assertTrue(larch["results"])
        self.assertTrue(
            all(h["doc"] == "front-brake-pads-larch" for h in larch["results"])
        )
        alias = self.get("/api/search", params={"q": "break fluid"}).json()
        self.assertTrue(alias["results"])
        empty = self.get("/api/search", params={"q": "the what"}).json()
        self.assertEqual(
            empty,
            {"results": [], "related": [], "nothing_matched": True, "searched_for": []},
        )
        self.assertEqual(
            self.get(
                "/api/search", params={"q": "x", "vehicle": "Zephyr van"}
            ).status_code,
            422,
        )
        self.assertEqual(self.get("/api/search").status_code, 422)

    def test_search_expands_crew_words(self):
        body = self.get("/api/search", params={"q": "Juice?"}).json()
        self.assertFalse(body["nothing_matched"])
        self.assertIn("brake-fluid-flush", {h["doc"] for h in body["results"]})
        self.assertEqual(body["searched_for"], [{"term": "juice", "means": ["fluid"]}])
        plain = self.get("/api/search", params={"q": "brake fluid"}).json()
        self.assertEqual(plain["searched_for"], [])
        bare = RealServices(
            self.settings,
            self.root / "data",
            None,
            pipeline=self.pipeline,
            transcriber=self.voice,
            glossary=glossary.Glossary(version="t", note="", terms={}),
        )
        self.services = bare
        with TestClient(self.make_app(self.mode), base_url=BASE) as client:
            off = client.get("/api/search", params={"q": "Juice?"}, headers=API).json()
        self.assertTrue(off["nothing_matched"])
        self.assertEqual(off["searched_for"], [])

    def test_crew_word_ranks_the_intended_job(self):
        body = self.get(
            "/api/search", params={"q": "atf", "vehicle": "Larch pickup"}
        ).json()
        self.assertEqual(body["results"][0]["doc"], "transmission-fluid-service")
        self.assertFalse(
            [h for h in body["results"] if h["doc"] == "brake-fluid-flush"]
        )
        # With no vehicle chip, a crew word still widens only to what it means.
        unscoped = self.get("/api/search", params={"q": "atf"}).json()
        self.assertTrue(unscoped["results"])
        self.assertFalse(
            [h for h in unscoped["results"] if h["doc"] == "brake-fluid-flush"]
        )

    def test_note_requires_confirmed_scope(self):
        post = self.new_post(job="front-brake-pads").json()
        answer = self.post(
            f"/api/board/posts/{post['id']}/answers", who=CHRIS, json={"text": "noted"}
        ).json()
        self.post(f"/api/board/answers/{answer['id']}/approve", who=DANA)
        path = f"/api/board/answers/{answer['id']}/note"
        scope = {"vehicle": "Tarn sedan", "system": "Brakes", "job": "front-brake-pads"}
        for body in (
            {"target_doc": "front-brake-pads"},
            {"target_doc": "front-brake-pads", "confirmed_scope": None},
            {
                "target_doc": "front-brake-pads",
                "confirmed_scope": {**scope, "vehicle": "Larch pickup"},
            },
            {
                "target_doc": "front-brake-pads",
                "confirmed_scope": {**scope, "system": "Electrical"},
            },
            {"target_doc": "osha-brake-clutch-asbestos", "confirmed_scope": scope},
            {
                "target_doc": "rear-brake-pads",
                "confirmed_scope": {**scope, "job": "rear-brake-pads"},
            },
            {"target_doc": "no-such-doc", "confirmed_scope": scope},
        ):
            with self.subTest(body=body):
                self.assertEqual(self.post(path, who=DANA, json=body).status_code, 422)
        self.assertEqual(self.store.notes_for("front-brake-pads"), [])
        note = self.post(
            path,
            who=DANA,
            json={"target_doc": "front-brake-pads", "confirmed_scope": scope},
        )
        self.assertEqual(note.status_code, 200)
        self.fixture("note", note.json())
        self.assertEqual(
            (note.json()["post_id"], note.json()["answer_id"]), (post["id"], answer["id"])
        )
        thread = self.get(f"/api/board/posts/{post['id']}").json()
        self.assertEqual(thread["notes"], [note.json()])
        self.fixture("thread", thread)
        other = self.new_post("another question entirely").json()
        self.assertEqual(self.get(f"/api/board/posts/{other['id']}").json()["notes"], [])
        doc = self.get("/api/docs/front-brake-pads").json()
        self.assertEqual([n["note_id"] for n in doc["notes"]], [note.json()["note_id"]])
        self.fixture("doc", doc)
        removed = self.client.delete(
            f"/api/board/notes/{note.json()['note_id']}",
            headers={**API, "X-Employee-Id": DANA},
        )
        self.assertEqual(
            removed.json(), {"note_id": note.json()["note_id"], "removed": True}
        )
        self.fixture("note-removed", removed.json())
        self.assertEqual(self.get("/api/docs/front-brake-pads").json()["notes"], [])
        self.assertEqual(self.get(f"/api/board/posts/{post['id']}").json()["notes"], [])

    def test_payload_has_no_roster_data(self):
        self.post("/api/signin", json={"id": DANA})
        post = self.new_post(who=DANA).json()
        self.post(
            f"/api/board/posts/{post['id']}/answers", who=DANA, json={"text": "reply"}
        )
        self.post(
            "/api/ask",
            who=DANA,
            json={"request_id": str(uuid4()), "text": BRACKET, "vehicle": "Tarn sedan"},
        )
        self.post(
            "/api/ask", who=JORDAN, json={"request_id": str(uuid4()), "text": MISS}
        )
        self.assertTrue(self.j.calls)
        self.assertTrue(self.c.calls)
        blob = json.dumps([self.j.calls, self.c.calls], default=str)
        for person in self.roster:
            for value in (person.id, person.name, person.bay):
                self.assertNotIn(value, blob)
        for secret in (TOKEN, "X-Employee-Id", "Bearer"):
            self.assertNotIn(secret, blob)

    def test_board_sentinels_never_leave_board_routes(self):
        sent_q, sent_a, sent_n = "SENTQ9141", "SENTA9142", "SENTN9143"
        first = self.new_post(
            f"weather zeppelin forecast {sent_q}", job="front-brake-pads"
        ).json()
        a1 = self.post(
            f"/api/board/posts/{first['id']}/answers", who=CHRIS, json={"text": sent_a}
        ).json()
        self.post(f"/api/board/answers/{a1['id']}/approve", who=DANA)
        second = self.new_post("weather zeppelin radar", job="front-brake-pads").json()
        a2 = self.post(
            f"/api/board/posts/{second['id']}/answers", who=CHRIS, json={"text": sent_n}
        ).json()
        self.post(f"/api/board/answers/{a2['id']}/approve", who=DANA)
        scope = {"vehicle": "Tarn sedan", "system": "Brakes", "job": "front-brake-pads"}
        noted = self.post(
            f"/api/board/answers/{a2['id']}/note",
            who=DANA,
            json={"target_doc": "front-brake-pads", "confirmed_scope": scope},
        )
        self.assertEqual(noted.status_code, 200)
        # Severity classified each post's own text; from here on nothing may carry board text.
        self.j.calls.clear()
        outside = []
        for text in ("weather zeppelin", "weather zeppelin radar", BRACKET, MISS):
            response = self.ask(text, vehicle="Tarn sedan")
            self.assertEqual(response.status_code, 200)
            outside.append(response.text)
        pointed = self.ask(
            "weather zeppelin radar", vehicle="Tarn sedan", job="front-brake-pads"
        ).json()
        self.assertTrue(pointed["board"]["identical"])
        self.fixture("ask-none-board", pointed)
        for path, params in (
            ("/api/search", {"q": sent_n}),
            ("/api/search", {"q": sent_a}),
            ("/api/search", {"q": "weather zeppelin"}),
            ("/api/search", {"q": "front caliper bracket"}),
            ("/api/docs", {}),
            ("/api/docs/rear-brake-pads", {}),
            ("/api/docs/front-brake-pads-larch", {}),
            ("/api/vocabulary", {}),
            ("/api/vehicles", {}),
            ("/api/health", {}),
            ("/api/mode", {}),
        ):
            response = self.get(path, params=params)
            self.assertEqual(response.status_code, 200, path)
            outside.append(response.text)
        outside.append(
            json.dumps([self.j.calls, self.c.calls, self.logged()], default=str)
        )
        blob = "\n".join(outside)
        for sentinel in (sent_q, sent_a, sent_n):
            self.assertNotIn(sentinel, blob)
        detail = self.get("/api/docs/front-brake-pads").text
        self.assertIn(sent_n, detail)
        self.assertNotIn(sent_a, detail)
        self.assertNotIn(sent_q, detail)
        # Inside the board routes they are where they belong.
        self.assertIn(sent_a, self.get(f"/api/board/posts/{first['id']}").text)
        self.assertIn(sent_q, self.get("/api/board/posts").text)


class UnconfiguredTests(WebHarness):
    configured = False

    def test_unconfigured_ask_503_before_provider(self):
        with (
            patch(
                "app.http_transport.open_request", side_effect=AssertionError("network")
            ),
            patch(
                "app.jev.Client._once", side_effect=AssertionError("provider attempt")
            ),
        ):
            response = self.ask("what is the lug nut torque")
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json()["error"]["code"], "configuration_required")
            self.fixture("error", response.json())
            free = self.ask("weather zeppelin")
            self.assertEqual(free.status_code, 200)
            self.assertEqual(free.json()["verdict"], "NONE")
            post = self.new_post()
            self.assertEqual(post.status_code, 503)
            self.assertEqual(post.json()["error"]["code"], "configuration_required")
            self.assertEqual(self.store.list_posts(), [])


class TipRouteTests(WebHarness):
    configured = False  # clients=None and empty settings: any provider setup would fail loudly

    def test_team_tip_route_makes_no_provider_call(self):
        refuse = AssertionError("a tip touched a provider")
        with (
            patch("app.config.make_jev_client", side_effect=refuse),
            patch("app.config.make_claude_client", side_effect=refuse),
            patch("app.services.make_jev_client", side_effect=refuse),
            patch("app.pipeline.make_jev_client", side_effect=refuse),
            patch("app.pipeline.make_claude_client", side_effect=refuse),
            patch("app.jev.Client", side_effect=refuse),
            patch("app.claude.Client", side_effect=refuse),
            patch("app.http_transport.open_request", side_effect=refuse),
            patch.object(self.services, "classify_severity", side_effect=refuse),
        ):
            response = self.new_tip()
            self.assertEqual(response.status_code, 200)
            body = response.json()
            self.fixture("tip", body)
            self.assertEqual(
                (body["kind"], body["answer_count"], body["severity"]), ("tip", 1, "high")
            )
            self.assertEqual(
                (body["severity_classified"], body["status"], body["latest_reply_at"]),
                (False, "answered", None),
            )
            self.assertEqual((body["question"], body["system"]), (TIP, "Brakes"))
            self.assertEqual(body["author"]["id"], JORDAN)
            for text in ("", " ", "  \n\t "):
                with self.subTest(text=text):
                    blank = self.new_tip(text)
                    self.assertEqual(blank.status_code, 422)
                    self.assertEqual(blank.json()["error"]["code"], "invalid_input")
            for fields, status in (
                ({"vehicle": "Zephyr van"}, 422),
                ({"job": "../corpus/x"}, 422),
                ({"system": "Electrical"}, 422),
                ({"job": None, "system": "Engines"}, 422),
                ({"who": None}, 401),
                ({"who": "9999"}, 401),
            ):
                with self.subTest(fields=fields):
                    self.assertEqual(self.new_tip(**fields).status_code, status)
            repeat = self.new_tip(key="tip-k")
            self.assertEqual(self.new_tip(key="tip-k").json()["id"], repeat.json()["id"])
        self.assertEqual(len(self.store.list_posts()), 2)
        self.assertEqual(self.answer_count(), 2)
        self.assertEqual(self.logged(), [])
        self.assertEqual(self.log_bytes(), b"")


class FixtureTests(unittest.TestCase):
    def test_every_response_model_has_a_valid_fixture(self):
        files = {p.stem for p in FIXTURES.glob("*.json")}
        self.assertEqual(files, set(RESPONSES))
        for name, model in RESPONSES.items():
            with self.subTest(name=name):
                model.model_validate(
                    json.loads((FIXTURES / f"{name}.json").read_text())
                )


if __name__ == "__main__":
    unittest.main()
