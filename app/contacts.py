"""The shop's invented contacts "black book": suppliers, tow, repair and haulers.

Contacts are served to the Docs screens only. They are not corpus chunks, so they never reach the
index, Ask, the gates, a model payload or the request log.
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path

from app.paths import resource_path

VERSION = "contacts-v1"
PHONE = re.compile(r"^555-01\d\d$")
FIELDS = ("id", "name", "kind", "phone", "hours", "systems", "vehicle", "owner", "note")
ALL_VEHICLES = "all vehicles"


@dataclass(frozen=True)
class Contact:
    id: str
    name: str
    kind: str
    phone: str
    hours: str
    systems: tuple[str, ...]
    # A corpus vehicle, or "all vehicles".
    vehicle: str
    # The roster name of the crew member who keeps the relationship.
    owner: str
    note: str


def load(
    path: Path | None = None, *, systems: set[str], vehicles: set[str]
) -> tuple[Contact, ...]:
    path = resource_path("corpus/contacts.json") if path is None else Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"contacts file is not valid JSON: {error}") from error
    if not isinstance(data, dict) or data.get("version") != VERSION:
        raise ValueError(f"contacts file version must be {VERSION!r}")
    if not str(data.get("note", "")).startswith("SYNTHETIC"):
        raise ValueError("contacts file note must start with SYNTHETIC")
    rows = data.get("contacts")
    if not isinstance(rows, list) or not rows:
        raise ValueError("contacts file needs a contacts list")
    out, seen = [], set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != set(FIELDS):
            raise ValueError(f"each contact needs exactly {', '.join(FIELDS)}")
        text = [k for k in FIELDS if k != "systems"]
        if not all(isinstance(row[k], str) and row[k].strip() for k in text):
            raise ValueError("contact fields must be non-empty strings")
        if row["id"] in seen:
            raise ValueError(f"duplicate contact id: {row['id']}")
        seen.add(row["id"])
        if not PHONE.match(row["phone"]):
            raise ValueError(f"phone must be an invented 555-01xx number: {row['id']}")
        listed = row["systems"]
        if (
            not isinstance(listed, list)
            or not listed
            or not all(isinstance(s, str) and s in systems for s in listed)
        ):
            raise ValueError(f"contact names an unknown system: {row['id']}")
        if row["vehicle"] != ALL_VEHICLES and row["vehicle"] not in vehicles:
            raise ValueError(f"contact names an unknown vehicle: {row['id']}")
        out.append(Contact(**{**row, "systems": tuple(listed)}))
    return tuple(out)
