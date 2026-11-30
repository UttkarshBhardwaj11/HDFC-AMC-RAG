"""Server-Sent Event framing helpers."""

from __future__ import annotations

import json
from typing import Any


def frame(event: str, data: dict[str, Any]) -> str:
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return f"event: {event}\ndata: {payload}\n\n"


def parse_frames(body: str) -> list[tuple[str, dict[str, Any]]]:
    """Inverse of :func:`frame`, used by tests and the API evaluation harness."""
    events: list[tuple[str, dict[str, Any]]] = []
    name = ""
    for line in body.splitlines():
        if line.startswith("event: "):
            name = line[7:]
        elif line.startswith("data: "):
            events.append((name, json.loads(line[6:])))
    return events
