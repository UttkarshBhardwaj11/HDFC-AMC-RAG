"""Instruction-override detector."""

from __future__ import annotations

from guardrails.lexicons import patterns


def is_injection(text: str) -> bool:
    return any(pattern.search(text) for pattern in patterns("injection"))
