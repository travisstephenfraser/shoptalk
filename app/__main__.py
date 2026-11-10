"""Private stdin bootstrap, loopback-only socket, and parent-owned process lifetime."""

import argparse
import asyncio
import logging
import os
import select
import socket
import sys
import threading
import time
from pathlib import Path

import uvicorn

from app.config import load_settings
from app.paths import DataPaths, resource_path
from app.schemas import Bootstrap, ReadyEvent
from app.server import create_app
from app.services import RealServices

BOOTSTRAP_LIMIT = 16384


def read_bootstrap(fd: int) -> Bootstrap:
    deadline = time.monotonic() + 10
    data = bytearray()
    while len(data) <= BOOTSTRAP_LIMIT:
        remaining = deadline - time.monotonic()
        if remaining <= 0 or not select.select([fd], [], [], remaining)[0]:
            break
        byte = os.read(fd, 1)
        if not byte:
            break
        if byte == b"\n":
            return Bootstrap.model_validate_json(bytes(data))
        data.extend(byte)
    raise ValueError("missing or oversized bootstrap")


def watch_parent(fd: int, lost: threading.Event) -> None:
    try:
        while os.read(fd, 1024):
            pass
    finally:
        lost.set()
        # Bound exit even if a native/transport worker ignores cancellation.
        time.sleep(3)
        os._exit(0)


async def serve(
    settings, model_path: Path | None, parent_lost: threading.Event, data_dir: Path
) -> None:
    services = RealServices(settings, data_dir, model_path)
    app = create_app(settings, services)
    config = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=0,
        access_log=False,
        log_config=None,
        log_level="critical",
        server_header=False,
        proxy_headers=False,
        ws="none",
        loop="asyncio",
        http="h11",
        timeout_graceful_shutdown=2,
    )
    server = uvicorn.Server(config)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen(128)
        sock.setblocking(False)
        task = asyncio.create_task(server.serve(sockets=[sock]))
        while not server.started and not task.done() and not parent_lost.is_set():
            await asyncio.sleep(0.01)
        if server.started and not parent_lost.is_set():
            print(ReadyEvent(port=sock.getsockname()[1]).model_dump_json(), flush=True)
        while not task.done() and not parent_lost.is_set() and not server.should_exit:
            await asyncio.sleep(0.05)
        services.close()
        server.should_exit = True
        try:
            await task
        finally:
            services.close()


def main() -> None:
    # Restrict newly created application data; no key or audio is ever written.
    os.umask(0o077)
    logging.disable(logging.CRITICAL)
    parser = argparse.ArgumentParser(description="Delightfully private desktop sidecar")
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--model-path", type=Path)
    parser.add_argument("--dotenv", type=Path)
    args = parser.parse_args()
    try:
        if args.dotenv is not None and not args.dotenv.is_absolute():
            raise ValueError("dotenv path must be absolute")
        bootstrap = read_bootstrap(sys.stdin.fileno())
        settings = load_settings(
            environ=os.environ, dotenv_path=args.dotenv, overrides=bootstrap.overrides
        ).model_copy(update={"session_token": bootstrap.token})
    except Exception:  # noqa: BLE001 - never echo secret-bearing bootstrap/config errors
        print(
            "Backend bootstrap/configuration invalid; restart with protocol v2 settings.",
            file=sys.stderr,
        )
        raise SystemExit(2) from None
    try:
        if args.model_path is not None and not args.model_path.is_absolute():
            raise ValueError("model path must be absolute")
        resource_path("corpus")
        DataPaths.create(args.data_dir)
        lost = threading.Event()
        threading.Thread(
            target=watch_parent, args=(sys.stdin.fileno(), lost), daemon=True
        ).start()
        asyncio.run(serve(settings, args.model_path, lost, args.data_dir))
    except Exception:  # noqa: BLE001 - sanitized outer process boundary
        print(
            "Backend startup/runtime failed; check explicit paths and writable application data.",
            file=sys.stderr,
        )
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
