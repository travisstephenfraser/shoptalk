"""The one loader for the Jev pick prompt named by the session's config."""

import hashlib
import json

from app.config import Settings
from app.paths import resource_path


def load_pick(settings: Settings) -> tuple[dict, str]:
    """The pick prompt the config names, and the sha256 of its exact bytes."""
    raw = resource_path("prompts/" + settings.defaults["prompts"]["pick"]).read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()
