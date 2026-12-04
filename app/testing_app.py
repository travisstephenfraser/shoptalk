"""Test-only ShopTalk: the real web app over fake Jev, Claude and Whisper and a seeded board.

    uv run python -m app.testing_app [--mode team|session] [--port 5058] [--static ABS]

For the browser acceptance in web/e2e and the screenshots Travis compares with the mockups. The
routes, boundary and pipeline are the production ones (`app.web.create_web_app`, `Pipeline`,
`RealServices`); only the providers are fakes. The fakes come from tests/ (FakeJev and FakeClaude
in tests/test_pipeline.py), scripted per question below, so every answer state is reachable with a
known line. It makes no network call: the clients are always the fakes, the transcriber is a fake,
and inherited provider variables are cleared. The data directory is a fresh temporary one per run,
seeded with the same board every time.

Never part of the product: nothing under app/ imports this module, packaging/backend.spec excludes
it, and it imports from tests/, which the package never ships. Every value it shows is invented.
"""

import argparse
import atexit
import logging
import os
import re
import secrets
import shutil
import sqlite3
import sys
import tempfile
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from pydantic import SecretStr

from app import catalog as catalog_module
from app import claude
from app import contacts as contacts_module
from app import db
from app import roster as roster_module
from app.board import SqliteBoardStore
from app.config import load_settings
from app.paths import DataPaths
from app.pipeline import Pipeline
from app.schemas import TranscriptionResponse, VoiceStatus
from app.services import RealServices
from app.web import MODE_LABELS, clear_provider_env, create_web_app
from tests.test_pipeline import FakeClaude, FakeJev

ROOT = Path(__file__).resolve().parent.parent
ROSTER = ROOT / "roster.example.json"
STATIC = ROOT / "web" / "dist"
DEFAULT_PORT = 5058

# What the fake Whisper hears, whatever was recorded: a catalog line, so it passes in both modes.
HEARD = "what's the torque on the rear caliper bracket bolts"


@dataclass(frozen=True)
class Line:
    """How the fakes treat one question. `title`/`pick` name the passage Jev picks (matched in the
    passage text as FakeJev does); `cite` is a regex for the sentence Claude answers with and cites;
    `uncited` makes Claude answer without citations (the check blocks it twice: FAIL); `invalid`
    makes Jev reply from the wrong model (validation fails: ERROR)."""

    title: str = ""
    pick: str = ""
    kind: str = "step"
    severity: str = "medium"
    cite: str | None = None
    uncited: bool = False
    invalid: bool = False


# Keyed by catalog.normalise (so the catalog's variants and Whisper punctuation land on the same line),
# then by the vehicle chip ("*" for any chip, None for no chip). The state each entry reaches through
# the real pipeline and gates is asserted in tests/test_testing_app.py (STATES).
ANY = "*"
LINES: dict[str, dict] = {
    # PASS (the Tarn sedan's document; with the Larch chip the real filter leaves nothing to pick).
    "what is the torque on the rear caliper bracket bolts": {
        ANY: Line(
            title="Tarn sedan | Rear brake pad replacement",
            pick="5. Fit new pads and torque",
            cite=r"Tighten the rear caliper bracket bolts to \d+ ft-lb\.",
        )
    },
    # The chooser with no chip; PASS with the Tarn chip; FAIL (Claude answers uncited twice, so
    # the closest passage is shown) with the Larch chip.
    "how tight do the front caliper bracket bolts go": {
        ANY: Line(
            title="| Front brake pad replacement",
            pick="5. Fit new pads and torque",
            cite=r"Tighten the front caliper bracket bolts to \d+ ft-lb\.",
        ),
        "Larch pickup": Line(
            title="Larch pickup | Front brake pad replacement",
            pick="5. Fit new pads and torque",
            uncited=True,
        ),
    },
    # QUOTED hazard.
    "can i work under the car on just the jack": {
        ANY: Line(
            title="Shop-wide safety rules", pick="Jack stands", kind="hazard", severity="high"
        )
    },
    # QUOTED steps (team mode; no catalog line reaches the whole-job rule, see docs/web-app.md).
    "walk me through the rear brake pad replacement": {
        ANY: Line(
            title="Tarn sedan | Rear brake pad replacement", pick="Overview", kind="task"
        )
    },
    # The chooser: no vehicle named and the documents disagree.
    "what is the lug nut torque": {
        ANY: Line(title="| Front brake pad replacement", pick="6. Finish")
    },
    # NONE (Jev picks none; the board pointer is related with the Tarn chip); ERROR (Jev replies
    # from the wrong model, so validation fails) with the Larch chip.
    "what is the torque for the spark plugs": {
        "Larch pickup": Line(title="\x00", pick="\x00", invalid=True, severity="high")
    },
}
# Everything else (the wheel-bearing line among them): Jev picks "none", a NONE.
NO_PICK = Line(title="\x00", pick="\x00")


class Fakes:
    """What the fakes share: the vehicle chip of the request in flight (one at a time)."""

    vehicle: str | None = None


def line_for(text: str, vehicle: str | None) -> Line:
    entry = LINES.get(catalog_module.normalise(text), {})
    return entry.get(vehicle, entry.get(ANY, NO_PICK))


class ScriptedJev(FakeJev):
    """FakeJev, told per question and chip which passage to pick. Unknown questions pick none."""

    def __init__(self, fakes: Fakes):
        super().__init__()
        self.fakes = fakes

    def call(self, request, *, budget=None):
        state = request["state"]
        question = state if isinstance(state, str) else state["question"]
        line = line_for(question, self.fakes.vehicle)
        self.title, self.pick, self.kind = line.title, line.pick, line.kind
        self.severity = line.severity
        self.invalid = line.invalid
        return super().call(request, budget=budget)


class ScriptedPipeline(Pipeline):
    """The real pipeline; it only tells the fakes which chip the request carries."""

    def __init__(self, *args, fakes: Fakes, **kwargs):
        super().__init__(*args, **kwargs)
        self.fakes = fakes

    def ask(self, text, *, vehicle=None, **kwargs):
        self.fakes.vehicle = vehicle
        try:
            return super().ask(text, vehicle=vehicle, **kwargs)
        finally:
            self.fakes.vehicle = None


class ScriptedClaude(FakeClaude):
    """FakeClaude, answering with the scripted sentence found in the source and citing it."""

    def __init__(self, fakes: Fakes):
        super().__init__()
        self.fakes = fakes

    def complete(self, body, *, budget=None):
        content = body["messages"][0]["content"]
        question = content[-1]["text"]
        source = content[0]["source"]["data"]
        line = line_for(question, self.fakes.vehicle)
        if line.uncited:
            self.calls.append(body)
            reply = "Tighten them to the usual spec."
            return claude.Completion(
                [{"type": "text", "text": reply, "citations": []}],
                self.model,
                20,
                10,
                self.cost,
            )
        found = re.search(line.cite, source) if line.cite else None
        self.cite = found.group(0) if found else None
        return super().complete(body, budget=budget)


class ScriptedVoice:
    """The fake Whisper: ready, and always hears HEARD."""

    budget = None

    def status(self):
        return VoiceStatus(available=True, model_present=True, reason="ready")

    def transcribe(self, data, *, request_id, cancel):
        return TranscriptionResponse(
            request_id=request_id, heard=HEARD, timings_ms={"transcribe": 12.5}
        )


# --- the seeded board ------------------------------------------------------------------------

WHEEL_BEARING = "What's the torque on the rear wheel bearing nut?"
SPARK_PLUGS_RELATED = "Spark plug torque on the Tarn sedan, anyone?"
FLUSH = "Do we flush brake fluid on every pad job?"
WARNING_LIGHT = "Is it OK to drive the Larch pickup with the brake warning light on?"
APPROVED_ANSWER = (
    "Only when the fluid is dark or past two years. Check the date tag on the cap."
)


def seed(store: SqliteBoardStore, people: dict, documents: dict) -> dict:
    """The same board every run: an open post (the wheel-bearing miss, so Ask finds it identical),
    an answered one (related to the spark-plug miss), an approved one with a lead's note on its
    document, and an open high-severity one. Returns the ids the specs name."""
    jordan, dana, chris, priya = (people[i] for i in ("4417", "5120", "3301", "2208"))
    key = iter(f"seed-{n}" for n in range(100))

    def post(author, question, severity, vehicle, job=None, system=None):
        return store.create_post(
            author, question, severity, True, vehicle, job, system, next(key)
        )

    open_post = post(chris, WHEEL_BEARING, "medium", "Tarn sedan")
    answered = post(priya, SPARK_PLUGS_RELATED, "low", "Tarn sedan")
    store.add_answer(
        answered["id"], jordan, "I think it's in the service binder, not our docs."
    )
    approved = post(jordan, FLUSH, "medium", "Tarn sedan", "front-brake-pads", "Brakes")
    first = store.add_answer(
        approved["id"], chris, "Every pad job on the Tarn, to be safe."
    )
    lead_answer = store.add_answer(approved["id"], dana, APPROVED_ANSWER)
    store.vote(first["id"], jordan)
    store.vote(lead_answer["id"], jordan)
    store.vote(lead_answer["id"], priya)
    store.approve(lead_answer["id"], dana)
    note = store.add_note(
        lead_answer["id"],
        dana,
        "front-brake-pads",
        {"vehicle": "Tarn sedan", "system": "Brakes", "job": "front-brake-pads"},
        documents,
    )
    high = post(priya, WARNING_LIGHT, "high", "Larch pickup")
    return {
        "open": open_post["id"],
        "answered": answered["id"],
        "approved": approved["id"],
        "high": high["id"],
        "approved_answer": lead_answer["id"],
        "note": note["note_id"],
    }


def backdate(board_path: Path) -> None:
    """Spread the seeded times over the last day so the feed's "ago" labels differ."""
    with closing(sqlite3.connect(board_path)) as conn, conn:
        for table, hours in (("posts", (5, 3, 26, 1)), ("answers", (2, 4, 3, 3))):
            ids = [r[0] for r in conn.execute(f"select id from {table} order by id")]
            for row_id, h in zip(ids, hours):
                conn.execute(
                    f"update {table} set created_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now', ?)"
                    " where id = ?",
                    (f"-{h} hours", row_id),
                )
        # Each seeded write's activity entry takes its post's or answer's new time.
        conn.execute(
            "update activity set created_at = (select created_at from answers"
            " where answers.id = activity.answer_id) where kind = 'answer'"
        )
        conn.execute(
            "update activity set created_at = (select created_at from posts"
            " where posts.id = activity.post_id) where kind in ('question', 'tip')"
        )


@dataclass(frozen=True)
class TestingApp:
    app: object
    services: RealServices
    board: SqliteBoardStore
    seeded: dict
    data_dir: Path


def build(
    mode: str = "team",
    *,
    data_dir: Path,
    static: Path = STATIC,
    port: int = DEFAULT_PORT,
    public_origin: str | None = None,
    session_token: str | None = None,
) -> TestingApp:
    if mode not in MODE_LABELS:
        raise ValueError("mode is team or session")
    clear_provider_env(os.environ)
    settings = load_settings(environ={}).model_copy(
        update={"session_token": SecretStr(session_token or secrets.token_hex(32))}
    )
    paths = DataPaths.create(Path(data_dir))
    data_dir = paths.root
    fakes = Fakes()
    jev_fake, claude_fake = ScriptedJev(fakes), ScriptedClaude(fakes)
    # As `launch` does: session mode gets its own board file and never sees team posts or notes.
    board = SqliteBoardStore(paths.session_board if mode == "session" else paths.board)
    pipeline = ScriptedPipeline(
        settings,
        Path(data_dir),
        clients=lambda: (jev_fake, claude_fake),
        board=board,
        fakes=fakes,
    )
    services = RealServices(
        settings, Path(data_dir), None, pipeline=pipeline, transcriber=ScriptedVoice()
    )
    people = roster_module.load(ROSTER)
    documents = {d["doc"]: d for d in services.documents()}
    seeded = seed(board, {p.id: p for p in people}, documents)
    backdate(board.path)
    app = create_web_app(
        settings,
        services,
        board,
        people,
        catalog_module.load(),
        contacts_module.load(
            systems=set(db.SYSTEMS), vehicles=set(services.vehicles())
        ),
        mode,
        Path(static),
        port,
        public_origin=public_origin,
    )
    return TestingApp(app, services, board, seeded, Path(data_dir))


def main(argv=None) -> None:
    import uvicorn

    parser = argparse.ArgumentParser(
        prog="python -m app.testing_app", description="ShopTalk over fakes (tests only)"
    )
    parser.add_argument("--mode", choices=tuple(MODE_LABELS), default="team")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--static", type=Path, default=STATIC)
    args = parser.parse_args(argv)
    if not (args.static / "index.html").is_file():
        print("Build the front end first: pnpm --dir web build", file=sys.stderr)
        raise SystemExit(2)
    os.umask(0o077)
    logging.disable(logging.CRITICAL)
    data_dir = Path(tempfile.mkdtemp(prefix="shoptalk-testing-"))
    atexit.register(shutil.rmtree, data_dir, True)
    built = build(args.mode, data_dir=data_dir, static=args.static, port=args.port)
    print(
        f"ShopTalk TESTING app ({MODE_LABELS[args.mode]}, fake providers) on "
        f"http://127.0.0.1:{args.port}/",
        flush=True,
    )
    config = uvicorn.Config(
        built.app,
        host="127.0.0.1",
        port=args.port,
        access_log=False,
        log_config=None,
        log_level="critical",
        server_header=False,
        proxy_headers=False,
        ws="none",
        loop="asyncio",
        http="h11",
        timeout_graceful_shutdown=1,
    )
    try:
        uvicorn.Server(config).run()
    finally:
        built.services.close()


if __name__ == "__main__":
    main()
