"""Read-only bundled resources are distinct from explicitly writable app data."""

import sys
from dataclasses import dataclass
from pathlib import Path


def resource_path(relative: str) -> Path:
    base = Path(
        getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent)
    ).resolve()
    path = (base / relative).resolve()
    if not path.is_relative_to(base) or not path.exists():
        raise FileNotFoundError("required application resource is missing")
    return path


@dataclass(frozen=True)
class DataPaths:
    root: Path

    @classmethod
    def create(cls, root: Path) -> "DataPaths":
        if not root.is_absolute():
            raise ValueError("data directory must be absolute")
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
        return cls(root.resolve())

    @property
    def index(self) -> Path:
        return self.root / "index.sqlite3"

    @property
    def logs(self) -> Path:
        return self.root / "requests.sqlite3"

    @property
    def board(self) -> Path:
        return self.root / "board.sqlite3"

    @property
    def session_board(self) -> Path:
        # Session mode's own board: it never reads or republishes team posts, replies or notes.
        return self.root / "session-board.sqlite3"
