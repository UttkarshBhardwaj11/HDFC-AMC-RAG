"""Advice / recommendation / suitability detector."""

from __future__ import annotations

from guardrails.lexicons import patterns


def is_advice(text: str) -> bool:
    return any(pattern.search(text) for pattern in patterns("advice"))
