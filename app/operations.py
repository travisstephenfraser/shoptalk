"""Per-operation deadlines and cancellation, including late blocking/native calls."""

import queue
import threading
import time
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")


class Stopped(Exception):
    def __init__(self, cancelled: bool):
        super().__init__(
            "Operation cancelled." if cancelled else "Operation deadline exceeded."
        )
        self.cancelled = cancelled
        self.attempts = 0


class CeilingExceeded(Stopped):
    """A stage/attempt ceiling, not expiration of the shared operation budget."""

    def __init__(self):
        super().__init__(False)


class Budget:
    def __init__(self, cancel: threading.Event, seconds: float):
        self.cancel = cancel
        self.deadline = time.monotonic() + seconds
        self.pending: list[threading.Event] = []

    def check(self) -> None:
        if self.cancel.is_set() or time.monotonic() >= self.deadline:
            raise Stopped(self.cancel.is_set())

    def remaining(self, ceiling: float) -> float:
        self.check()
        return min(ceiling, self.deadline - time.monotonic())

    def call(self, function: Callable[[], T], ceiling: float) -> T:
        """Bound wall time even if a blocking transport ignores its socket timeout.

        Abandoned calls may finish/bill. Services retain the busy lease until
        pending workers finish; no subsequent stage consumes their stale result.
        """
        end = time.monotonic() + self.remaining(ceiling)
        result: queue.Queue = queue.Queue(maxsize=1)
        done = threading.Event()
        self.pending.append(done)

        def run():
            try:
                self.check()
                result.put((True, function()))
            except Exception as error:  # noqa: BLE001 - return failure to owning worker
                result.put((False, error))
            finally:
                done.set()

        threading.Thread(target=run, daemon=True).start()
        while True:
            try:
                ok, value = result.get(
                    timeout=min(0.02, max(0.001, end - time.monotonic()))
                )
            except queue.Empty:
                self.check()
                if time.monotonic() >= end:
                    raise CeilingExceeded() from None
                continue
            if ok:
                return value
            raise value
