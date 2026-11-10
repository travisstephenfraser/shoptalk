"""A fictional shop roster: who may post, answer, vote (everyone) and approve or note (leads)."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

ROLES = ("technician", "lead")


@dataclass(frozen=True)
class Employee:
    id: str
    name: str
    role: Literal["technician", "lead"]
    bay: str


def load(path) -> list[Employee]:
    rows = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(rows, list):
        raise ValueError("roster must be a list of employees")
    people, seen = [], set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"id", "name", "role", "bay"}:
            raise ValueError("each employee needs exactly id, name, role and bay")
        if not all(isinstance(row[k], str) and row[k].strip() for k in row):
            raise ValueError("employee fields must be non-empty strings")
        if row["role"] not in ROLES:
            raise ValueError(f"unknown role: {row['role']!r}")
        if row["id"] in seen:
            raise ValueError(f"duplicate employee id: {row['id']}")
        seen.add(row["id"])
        people.append(Employee(row["id"], row["name"], row["role"], row["bay"]))
    return people
