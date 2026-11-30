"""Shape B/C refusal copy and the single link attached to each refusal."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from guardrails.lexicons import reply
from ingest.config import Settings

DETECTOR_TO_LEXICON = {
    "pii": "pii",
    "injection": "injection",
    "advice": "advice",
    "performance": "performance",
    "scope": "scope",
}


def refusal_text(detector: str) -> str:
    return reply(DETECTOR_TO_LEXICON.get(detector, "scope"))


def refusal_source(detector: str, settings: Settings) -> tuple[str, str]:
    """One allowlisted link: educational for policy refusals, AMC for scope."""
    if detector == "scope":
        doc = settings.doc("amc_hdfc")
        return doc.name, doc.url
    url = settings.educational_links[0]
    return "Groww investor education", url


def refusal_events(
    detector: str, settings: Settings
) -> Iterator[tuple[str, dict[str, Any]]]:
    body = refusal_text(detector)
    words = body.split(" ")
    for start in range(0, len(words), 6):
        yield "token", {"delta": " ".join(words[start : start + 6]) + " "}
    name, url = refusal_source(detector, settings)
    yield "meta", {
        "kind": "refusal",
        "intent": detector.upper(),
        "scheme_id": None,
        "field": None,
        "confidence": 1.0,
        "verification": "guardrail",
    }
    yield "source", {"name": name, "url": url, "snapshot_date": None}
