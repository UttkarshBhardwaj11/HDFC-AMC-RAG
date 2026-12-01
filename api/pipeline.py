"""Chat orchestration: guard -> understand -> retrieve -> answer.

Kept separate from the HTTP route so the same pipeline can be exercised in
unit tests and by the P8 evaluation harness.
"""

from __future__ import annotations

import time
import uuid
from collections.abc import Iterator
from typing import Any

from api.session import store
from generation.answerer import iter_answer
from guardrails import check
from guardrails.templates import refusal_events
from ingest.config import load_settings
from retrieval.retriever import retrieve_for_text


def iter_chat(
    message: str, session_id: str | None = None
) -> Iterator[tuple[str, dict[str, Any]]]:
    started = time.monotonic()
    trace_id = uuid.uuid4().hex[:12]
    session_id = session_id or store.new_id()

    settings = load_settings()

    # ① Guardrails run before understanding/retrieval. Refused inputs are
    #    never stored in the session and never reach an embedding model.
    guard = check(message)
    if guard.refused:
        for event, data in refusal_events(guard.detector or "scope", settings):
            yield event, data
        yield "done", {
            "trace_id": trace_id,
            "session_id": session_id,
            "latency_ms": int((time.monotonic() - started) * 1000),
            "guardrail": guard.kind,
        }
        return

    # Prior user turn is used only to resolve terse follow-ups such as "all"
    # or "what about the expense ratio?".
    previous_user = next(
        (turn.content for turn in reversed(store.get(session_id)) if turn.role == "user"),
        None,
    )
    q, ev, _ = retrieve_for_text(message, context=previous_user)

    body_parts: list[str] = []
    for event, data in iter_answer(q, ev, settings):
        if event == "token":
            body_parts.append(str(data["delta"]))
        yield event, data

    store.append(session_id, "user", message)
    store.append(session_id, "assistant", "".join(body_parts))
    yield "done", {
        "trace_id": trace_id,
        "session_id": session_id,
        "latency_ms": int((time.monotonic() - started) * 1000),
    }
