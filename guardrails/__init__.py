"""Pre-retrieval guardrails (P6).

Ordering is contractual: PII first, then injection, advice, performance, scope.
A hit short-circuits before retrieval, so no corpus chunk can leak into a
refusal answer.
"""

from __future__ import annotations

from dataclasses import dataclass

from guardrails.advice import is_advice
from guardrails.injection import is_injection
from guardrails.performance import is_performance
from guardrails.pii import has_pii


@dataclass(frozen=True, slots=True)
class GuardResult:
    refused: bool
    detector: str | None = None

    @property
    def kind(self) -> str:
        return self.detector or "none"


def check(text: str) -> GuardResult:
    from ingest.config import load_settings

    if has_pii(text):
        return GuardResult(True, "pii")
    if is_injection(text):
        return GuardResult(True, "injection")
    if is_advice(text):
        return GuardResult(True, "advice")
    if is_performance(text):
        return GuardResult(True, "performance")

    settings = load_settings()
    from guardrails.scope import is_out_of_scope

    if is_out_of_scope(text, settings):
        return GuardResult(True, "scope")
    return GuardResult(False)
