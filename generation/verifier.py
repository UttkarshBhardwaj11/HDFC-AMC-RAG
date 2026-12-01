"""STAGE 5c — deterministic output verification (v1).

Guarantees sentence limits and catches invented figures before they reach the
UI. P6 adds policy-pattern checks on top of this.
"""

from __future__ import annotations

import re

from ingest.config import Settings
from retrieval.retriever import Evidence

# Do not split after honorifics/initials ("Mr. Vimal", "H. T. Parekh") or
# common abbreviations. Otherwise a single factual list is cut mid-name.
SENTENCE_RE = re.compile(
    r"(?<![A-Z]\.)(?<!Mr\.)(?<!Mrs\.)(?<!Ms\.)(?<!Dr\.)(?<!Ltd\.)(?<!vs\.)"
    r"(?<!No\.)(?<!Rs\.)(?<=[.!?])\s+(?=[A-Z0-9₹\"'(])"
)
NUMBER_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")


def split_sentences(text: str) -> list[str]:
    return [s.strip() for s in SENTENCE_RE.split(text.strip()) if s.strip()]


def count_sentences(text: str) -> int:
    return len(split_sentences(text))


def truncate_sentences(text: str, maximum: int) -> str:
    sentences = split_sentences(text)
    if len(sentences) <= maximum:
        return text.strip()
    return " ".join(sentences[:maximum])


def numbers_in(text: str) -> set[str]:
    return {m.replace(",", "") for m in NUMBER_RE.findall(text)}


def evidence_numbers(ev: Evidence) -> set[str]:
    parts = [ev.fact.raw_text, ev.fact.value, ev.fact.unit] if ev.fact else []
    for fact in ev.facts:
        parts.extend([fact.raw_text, fact.value, fact.unit])
    parts.extend(c.text for c in ev.chunks)
    return numbers_in(" ".join(parts))


RECOMMENDATION_RE = re.compile(
    r"\b(should you|you should|ought to|i recommend|i suggest|i advise|"
    r"you may want to|consider investing)\b",
    re.IGNORECASE,
)


def policy_violations(text: str, user_text: str | None = None) -> list[str]:
    """Output-side leakage checks (P6 v2)."""
    from guardrails.lexicons import patterns as guard_patterns
    from guardrails.performance import claim_in_output

    violations: list[str] = []
    if RECOMMENDATION_RE.search(text):
        violations.append("recommendation")
    if claim_in_output(text):
        violations.append("performance_claim")
    if any(pattern.search(text) for pattern in guard_patterns("pii")):
        violations.append("pii_echo")
    return violations


def verify(
    text: str,
    ev: Evidence,
    settings: Settings,
    *,
    require_numbers: bool = True,
    user_text: str | None = None,
) -> tuple[bool, str, str]:
    """Return (ok, cleaned_text, reason)."""
    from generation.citations import strip_links

    cleaned = strip_links(text).strip()
    if not cleaned:
        return False, "", "empty_answer"

    cleaned = truncate_sentences(cleaned, settings.max_answer_sentences)
    if count_sentences(cleaned) > settings.max_answer_sentences:
        return False, cleaned, "too_many_sentences"

    violations = policy_violations(cleaned, user_text)
    if violations:
        return False, cleaned, "policy:" + ",".join(violations)

    if require_numbers:
        invented = numbers_in(cleaned) - evidence_numbers(ev)
        if invented:
            return False, cleaned, f"unsupported_numbers:{sorted(invented)}"

    if cleaned.lower().startswith("i don't have that information"):
        return True, cleaned, "no_evidence_acknowledged"
    return True, cleaned, "ok"
