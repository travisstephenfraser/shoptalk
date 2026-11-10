"""The hosted team demo: the test app over fake providers behind a shared team code.

`deploy/vercel_demo.py` is demo-only code outside `app/`: nothing under `app/` imports it and the
desktop package never contains it.
"""

import asyncio
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from deploy import vercel_demo
from tests.test_web import make_static

ORIGIN = "https://shoptalk-demo.example"
HOST = "shoptalk-demo.example"
CODE = "orange-lift-4417-bracket"


def call(app, method, path, headers=(), body=b""):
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
                "scheme": "https",
                "path": path,
                "raw_path": path.encode(),
                "query_string": b"",
                "root_path": "",
                "headers": [(k.lower().encode(), v.encode()) for k, v in headers],
                "client": ("203.0.113.9", 50000),
                "server": (HOST, 443),
            },
            receive,
            send,
        )
        start = next(m for m in sent if m["type"] == "http.response.start")
        body_out = b"".join(
            m.get("body", b"") for m in sent if m["type"] == "http.response.body"
        )
        return start["status"], dict(start["headers"]), body_out, start["headers"]

    return asyncio.run(run())


class VercelDemoTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.static = make_static(Path(self.temp.name))
        env = {"SHOPTALK_DEMO_CODE": CODE, "SHOPTALK_DEMO_ORIGIN": ORIGIN}
        self.app = vercel_demo.create(
            environ=env, data_dir=Path(self.temp.name) / "data", static=self.static
        )
        self.addCleanup(self.app.close)
        self.host = [("Host", HOST)]

    def unlock(self, code=CODE):
        body = f"code={code}".encode()
        return call(
            self.app,
            "POST",
            "/app/unlock",
            self.host
            + [
                ("Content-Type", "application/x-www-form-urlencoded"),
                ("Origin", ORIGIN),
            ],
            body,
        )

    def cookie(self):
        status, headers, _, raw = self.unlock()
        self.assertEqual(status, 303)
        set_cookie = next(v for k, v in raw if k == b"set-cookie").decode()
        return set_cookie.split(";")[0]

    def test_no_code_configured_serves_nothing(self):
        for env in (
            {},
            {"SHOPTALK_DEMO_CODE": "short", "SHOPTALK_DEMO_ORIGIN": ORIGIN},
            {"SHOPTALK_DEMO_CODE": CODE},
        ):
            with self.subTest(env=env), self.assertRaises(ValueError):
                vercel_demo.create(
                    environ=env, data_dir=Path(self.temp.name) / "x", static=self.static
                )

    def test_locked_page_is_the_code_form_and_nothing_else(self):
        status, headers, body, _ = call(self.app, "GET", "/app", self.host)
        self.assertEqual(status, 200)
        self.assertIn(b'name="code"', body)
        self.assertIn(b"resets", body)  # says the demo board resets
        self.assertNotIn(b"shoptalk-token", body)
        for path in ("/api/health", "/api/docs", "/assets/app.js", "/"):
            with self.subTest(path=path):
                status, _, body, _ = call(self.app, "GET", path, self.host)
                self.assertIn(status, (401, 404))
                self.assertNotIn(b"shoptalk-token", body)

    def test_wrong_code_is_refused_without_a_cookie(self):
        status, _, body, raw = self.unlock("orange-lift-4417-brackeT")
        self.assertEqual(status, 401)
        self.assertNotIn(b"set-cookie", [k for k, _ in raw])
        self.assertIn(b'name="code"', body)

    def test_right_code_sets_a_strict_cookie_and_opens_the_app(self):
        status, headers, _, raw = self.unlock()
        self.assertEqual((status, headers[b"location"]), (303, b"/app"))
        set_cookie = next(v for k, v in raw if k == b"set-cookie").decode().lower()
        for flag in ("httponly", "secure", "samesite=strict", "path=/"):
            self.assertIn(flag, set_cookie)
        self.assertNotIn(CODE.lower(), set_cookie)
        cookie = [("Cookie", self.cookie())]
        status, _, page, _ = call(self.app, "GET", "/app", self.host + cookie)
        self.assertEqual(status, 200)
        self.assertIn(b"shoptalk-token", page)
        token = (
            page.split(b'name="shoptalk-token" content="')[1].split(b'"')[0].decode()
        )
        api = [
            ("Authorization", f"Bearer {token}"),
            ("X-ShopTalk", "1"),
            ("Origin", ORIGIN),
        ]
        status, _, body, _ = call(
            self.app, "GET", "/api/mode", self.host + cookie + api
        )
        self.assertEqual((status, body), (200, b'{"mode":"team"}'))
        # The cookie alone is not the API's authentication.
        status, _, _, _ = call(self.app, "GET", "/api/mode", self.host + cookie)
        self.assertEqual(status, 401)
        # A forged cookie opens nothing.
        status, _, body, _ = call(
            self.app, "GET", "/app", self.host + [("Cookie", "shoptalk_demo=00")]
        )
        self.assertNotIn(b"shoptalk-token", body)

    def test_a_browser_form_post_unlocks(self):
        # Chrome sends Origin: null on a form POST from a no-referrer page; Sec-Fetch-Site says
        # same-origin. Found live on 2026-11-10: the team got "Cross-site request refused."
        form = [("Content-Type", "application/x-www-form-urlencoded")]
        for extra, ok in (
            ([("Origin", "null"), ("Sec-Fetch-Site", "same-origin")], True),
            ([("Sec-Fetch-Site", "same-origin")], True),
            ([("Origin", "null"), ("Sec-Fetch-Site", "cross-site")], False),
            ([("Origin", "null"), ("Sec-Fetch-Site", "same-site")], False),
            ([("Origin", "null")], False),
            ([], False),
            ([("Origin", "https://evil.example"), ("Sec-Fetch-Site", "same-origin")], False),
        ):
            with self.subTest(extra=extra):
                status, _, _, raw = call(
                    self.app, "POST", "/app/unlock", self.host + form + extra,
                    f"code={CODE}".encode(),
                )
                self.assertEqual(status == 303, ok, status)
                self.assertEqual(b"set-cookie" in [k for k, _ in raw], ok)
        # The form page lets the browser send its real Origin.
        _, headers, _, _ = call(self.app, "GET", "/app", self.host)
        self.assertEqual(headers[b"referrer-policy"], b"same-origin")

    def test_every_instance_shares_one_launch_token(self):
        # Found live on 2026-11-10: Vercel ran several instances, each with its own random token,
        # so a page from one and an API call to another got 401 ("Couldn't reach ShopTalk").
        def token(app):
            status, _, page, _ = call(app, "GET", "/app", self.host + [("Cookie", self.cookie())])
            self.assertEqual(status, 200)
            return page.split(b'name="shoptalk-token" content="')[1].split(b'"')[0]

        env = {"SHOPTALK_DEMO_CODE": CODE, "SHOPTALK_DEMO_ORIGIN": ORIGIN}
        twin = vercel_demo.create(environ=env, data_dir=Path(self.temp.name) / "twin", static=self.static)
        self.addCleanup(twin.close)
        self.assertEqual(token(self.app), token(twin))
        self.assertEqual(len(token(self.app)), 64)
        self.assertNotIn(token(self.app), self.cookie().encode())
        other = vercel_demo.create(
            environ={**env, "SHOPTALK_DEMO_CODE": CODE + "-x"},
            data_dir=Path(self.temp.name) / "other", static=self.static,
        )
        self.addCleanup(other.close)
        status, _, page, _ = call(other, "GET", "/app", self.host + [("Cookie", other.cookie_value())])
        self.assertNotEqual(page.split(b'name="shoptalk-token" content="')[1][:64], token(self.app))

    def test_unlock_refuses_a_cross_site_post_and_a_large_body(self):
        status, _, _, raw = call(
            self.app,
            "POST",
            "/app/unlock",
            self.host
            + [
                ("Content-Type", "application/x-www-form-urlencoded"),
                ("Origin", "https://evil.example"),
            ],
            f"code={CODE}".encode(),
        )
        self.assertEqual(status, 403)
        self.assertNotIn(b"set-cookie", [k for k, _ in raw])
        status, _, _, _ = call(
            self.app,
            "POST",
            "/app/unlock",
            self.host
            + [
                ("Content-Type", "application/x-www-form-urlencoded"),
                ("Origin", ORIGIN),
            ],
            b"code=" + b"a" * 5000,
        )
        self.assertEqual(status, 413)

    def test_wrong_host_is_refused_even_with_the_cookie(self):
        cookie = [("Cookie", self.cookie())]
        status, _, body, _ = call(
            self.app, "GET", "/app", [("Host", "127.0.0.1:5058")] + cookie
        )
        self.assertEqual(status, 400)
        self.assertNotIn(b"shoptalk-token", body)

    def test_demo_makes_no_provider_call_and_reads_no_provider_env(self):
        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "planted"}, clear=False):
            app = vercel_demo.create(
                environ={"SHOPTALK_DEMO_CODE": CODE, "SHOPTALK_DEMO_ORIGIN": ORIGIN},
                data_dir=Path(self.temp.name) / "data2",
                static=self.static,
            )
            self.addCleanup(app.close)
            self.assertNotIn("ANTHROPIC_API_KEY", os.environ)

    def test_app_package_never_imports_the_demo(self):
        root = Path(__file__).resolve().parent.parent
        for path in (root / "app").rglob("*.py"):
            with self.subTest(path=path.name):
                self.assertIsNone(
                    re.search(r"^\s*(?:from|import)\s+deploy\b", path.read_text(encoding="utf-8"), re.M)
                )
        spec = (root / "packaging" / "backend.spec").read_text(encoding="utf-8")
        self.assertNotIn("deploy", spec)
