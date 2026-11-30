"""PII detector. Never returns the matched span, only its kind."""

from __future__ import annotations

from guardrails.lexicons import patterns


def has_pii(text: str) -> bool:
    return any(pattern.search(text) for pattern in patterns("pii"))
