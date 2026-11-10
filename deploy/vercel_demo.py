"""The hosted team demo: the test app (fake providers, invented corpus) behind a shared team code.

Demo-only code outside `app/`: nothing under `app/` imports it and the desktop package never holds
it. `api/index.py` in the Vercel bundle (built by `deploy/build_vercel_demo.py`) calls `create()`.

Layers, outermost first:
- Host: the raw Host must be the configured public origin's host.
- Team code: `/app` shows a code form until the browser holds the `shoptalk_demo` cookie, an HMAC of
  the code (never the code itself). `/api/*` and `/assets/*` answer 401 without it.
- Then the unchanged web app (`app.web.create_web_app` with `public_origin`): launch token,
  `X-ShopTalk` and same-origin checks on every `/api` call. The cookie is never API authentication.

The board lives in each instance's temporary directory, so it resets when the instance is recycled
and two instances can show different boards; the code page says so. The launch token is derived
from the team code, so every instance accepts a page from any other. Environment: `SHOPTALK_DEMO_CODE` (at least 12 characters) and
`SHOPTALK_DEMO_ORIGIN` (an https origin). Missing or weak settings refuse to start.
"""

import hashlib
import hmac
import html
import os
import re
import tempfile
from pathlib import Path
from urllib.parse import parse_qs

COOKIE = "shoptalk_demo"
MIN_CODE = 12
MAX_BODY = 1024
MAX_AGE = 7 * 24 * 3600

FORM = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>ShopTalk team demo</title>
<style>body{{margin:0;font:16px/1.4 system-ui,sans-serif;background:#f4f1ea;color:#1c1b19}}
main{{max-width:360px;margin:15vh auto;padding:0 16px}}h1{{font-size:22px;margin:0 0 8px}}
p{{margin:0 0 16px;color:#55524b}}input,button{{font:inherit;width:100%;box-sizing:border-box;
min-height:46px;border-radius:8px;border:1px solid #b9b3a6;padding:0 12px;margin:0 0 12px}}
button{{background:#1c1b19;color:#fff;border:0;font-weight:700}}.err{{color:#9a2a1a}}</style></head>
<body><main><h1>ShopTalk team demo</h1>
<p>Enter the team code to open the prototype.</p>{error}
<form method="post" action="/app/unlock"><input name="code" type="password" autocomplete="current-password"
aria-label="Team code" required><button type="submit">Open ShopTalk</button></form>
<p>Fake answers over invented documents; nothing is sent to an AI service. The board resets when the
demo server sleeps, and two people may see different boards.</p></main></body></html>"""

FORM_HEADERS = [
    (b"content-type", b"text/html; charset=utf-8"),
    (b"cache-control", b"no-store"),
    (b"x-content-type-options", b"nosniff"),
    # same-origin, not no-referrer: under no-referrer a browser form POST carries Origin: null.
    (b"referrer-policy", b"same-origin"),
    (
        b"content-security-policy",
        b"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'",
    ),
]


async def _respond(send, status, body=b"", headers=()):
    await send({"type": "http.response.start", "status": status, "headers": list(headers)})
    await send({"type": "http.response.body", "body": body})


def _form(error: str = "") -> bytes:
    note = f'<p class="err">{html.escape(error)}</p>' if error else ""
    return FORM.format(error=note).encode("utf-8")


class DemoApp:
    def __init__(self, built, code: str, origin: str):
        self.built = built
        self.inner = built.app
        self.origin = origin.encode()
        self.host = origin.split("://", 1)[1].encode()
        self.code = code.encode()
        self.mark = hmac.new(self.code, b"shoptalk-demo-v1", hashlib.sha256).hexdigest().encode()

    def cookie_value(self) -> str:
        return f"{COOKIE}={self.mark.decode()}"

    def close(self):
        self.built.services.close()

    def _header(self, scope, name: bytes):
        return [v for k, v in scope["headers"] if k.lower() == name]

    def _unlocked(self, scope) -> bool:
        for raw in self._header(scope, b"cookie"):
            for part in raw.split(b";"):
                key, _, value = part.strip().partition(b"=")
                if key == COOKIE.encode() and hmac.compare_digest(value, self.mark):
                    return True
        return False

    def _same_origin(self, scope) -> bool:
        """The unlock POST came from this site: its Origin, or (when a browser sends no Origin or
        Origin: null) the browser-set Sec-Fetch-Site: same-origin. Anything else is refused."""
        origin = self._header(scope, b"origin")
        if origin == [self.origin]:
            return True
        if origin not in ([], [b"null"]):
            return False
        return self._header(scope, b"sec-fetch-site") == [b"same-origin"]

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.inner(scope, receive, send)
        if self._header(scope, b"host") != [self.host]:
            return await _respond(send, 400, b"Unknown host.", [(b"content-type", b"text/plain")])
        path, method = scope["path"], scope["method"]
        if path == "/app/unlock":
            if method != "POST":
                return await _respond(send, 405, b"", [(b"allow", b"POST")])
            return await self._unlock(scope, receive, send)
        if path in ("/app", "/app/"):
            if method != "GET":
                return await _respond(send, 405, b"", [(b"allow", b"GET")])
            if not self._unlocked(scope):
                return await _respond(send, 200, _form(), FORM_HEADERS)
            inner = dict(scope, path="/", raw_path=b"/")
            return await self.inner(inner, receive, send)
        if path == "/api" or path.startswith(("/api/", "/assets/")):
            if not self._unlocked(scope):
                return await _respond(
                    send, 401, b"Team code required.", [(b"content-type", b"text/plain")]
                )
            return await self.inner(scope, receive, send)
        return await _respond(send, 404, b"Not found.", [(b"content-type", b"text/plain")])

    async def _unlock(self, scope, receive, send):
        if not self._same_origin(scope):
            return await _respond(send, 403, b"Cross-site request refused.")
        body = b""
        while True:
            message = await receive()
            body += message.get("body", b"")
            if len(body) > MAX_BODY:
                return await _respond(send, 413, b"Too large.")
            if not message.get("more_body"):
                break
        supplied = parse_qs(body.decode("utf-8", "replace")).get("code", [""])[0]
        if not hmac.compare_digest(supplied.encode(), self.code):
            return await _respond(send, 401, _form("That code didn't work."), FORM_HEADERS)
        cookie = (
            f"{COOKIE}={self.mark.decode()}; Path=/; HttpOnly; Secure; SameSite=Strict; "
            f"Max-Age={MAX_AGE}"
        ).encode()
        return await _respond(
            send, 303, b"", [(b"location", b"/app"), (b"set-cookie", cookie), (b"cache-control", b"no-store")]
        )


def create(environ=None, *, data_dir: Path | None = None, static: Path | None = None) -> DemoApp:
    from app import testing_app  # imported here so a bad environment fails before any setup

    environ = os.environ if environ is None else environ
    code = environ.get("SHOPTALK_DEMO_CODE", "")
    origin = environ.get("SHOPTALK_DEMO_ORIGIN", "")
    if len(code) < MIN_CODE:
        raise ValueError(f"SHOPTALK_DEMO_CODE must be at least {MIN_CODE} characters")
    if not re.fullmatch(r"https://[a-z0-9.-]+", origin):
        raise ValueError("SHOPTALK_DEMO_ORIGIN must be an https origin")
    data_dir = Path(data_dir or tempfile.mkdtemp(prefix="shoptalk-demo-"))
    built = testing_app.build(
        "team",
        data_dir=data_dir,
        static=static or testing_app.STATIC,
        public_origin=origin,
        # One token for every instance: Vercel runs several, and a page from one must work against
        # the API of another. Derived from the team code, distinct from the cookie's HMAC.
        session_token=hmac.new(code.encode(), b"shoptalk-demo-token-v1", hashlib.sha256).hexdigest(),
    )
    return DemoApp(built, code, origin)
