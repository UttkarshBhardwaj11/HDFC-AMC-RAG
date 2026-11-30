"""Minimal in-memory session store (FR-9).

Only role/content turns are kept; no PII is persisted because guardrails
reject such messages before they reach this store.
"""

from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass

TTL_SECONDS = 30 * 60
MAX_TURNS = 8


@dataclass(frozen=True, slots=True)
class Turn:
    role: str
    content: str


class SessionStore:
    def __init__(self) -> None:
        self._sessions: dict[str, tuple[float, list[Turn]]] = {}
        self._lock = threading.Lock()

    def new_id(self) -> str:
        return uuid.uuid4().hex[:12]

    def get(self, session_id: str) -> list[Turn]:
        with self._lock:
            entry = self._sessions.get(session_id)
            if entry is None:
                return []
            touched, turns = entry
            if time.monotonic() - touched > TTL_SECONDS:
                self._sessions.pop(session_id, None)
                return []
            self._sessions[session_id] = (time.monotonic(), turns)
            return list(turns)

    def append(self, session_id: str, role: str, content: str) -> None:
        with self._lock:
            _, turns = self._sessions.get(session_id, (time.monotonic(), []))
            turns.append(Turn(role=role, content=content))
            self._sessions[session_id] = (time.monotonic(), turns[-MAX_TURNS:])


store = SessionStore()
