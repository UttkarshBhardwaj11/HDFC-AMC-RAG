"""Windows console helpers (cp1252 cannot print ₹ or '·')."""

from __future__ import annotations

import sys


def setup_stdout() -> None:
    """Best-effort UTF-8 stdout so CLI demos never crash on ₹ or ·."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except (AttributeError, ValueError):  # pragma: no cover - non-tty
            pass
