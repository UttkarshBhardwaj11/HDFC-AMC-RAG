"""STAGE 5d — Evidence -> answer events.

Fact-shaped answers are templated (no LLM call, so they cannot hallucinate).
Prose answers are generated, verified, and only then streamed in small chunks.
Yielded events follow the contract: token* -> meta -> source.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Any

from generation.citations import validate_source
from generation.prompts import build_messages
from generation.verifier import verify
from ingest.config import Settings, is_educational
from ingest.models import Fact
from retrieval.query_understanding import Intent, Query
from retrieval.retriever import Evidence

THINK_RE = re.compile(r"(?is)<think(?:ing)?>.*?</think(?:ing)?>")


def compose_fact_sentence(fact: Fact) -> str:
    scheme = fact.scheme or "The scheme"
    value = fact.value.strip()
    field = fact.field

    if field == "expense_ratio":
        return f"The expense ratio of {scheme} ({fact.plan} {fact.option}) is {value}%."
    if field == "exit_load":
        return f"The exit load for {scheme} is {value}."
    if field == "min_sip":
        return f"The minimum SIP for {scheme} is ₹{value}."
    if field == "min_lumpsum":
        return f"The minimum lumpsum investment for {scheme} is ₹{value}."
    if field == "lock_in":
        if value.lower().startswith("no lock"):
            return f"{scheme} has no lock-in period."
        return f"{scheme} has a lock-in period of {value}."
    if field == "riskometer":
        return f"The riskometer rating for {scheme} is {value.rstrip('.')}."
    if field == "benchmark":
        return f"The benchmark for {scheme} is {value}."
    if field == "fund_manager":
        return f"The fund manager of {scheme} is {value}."
    if field == "category":
        return f"{scheme} belongs to the {value} category."
    if field == "plan_option":
        return f"{scheme} is available in the {value} plan."
    if field == "statement_download":
        return value.rstrip()
    if field == "aum":
        try:
            shown = f"₹{float(value):,.2f} Cr"
        except ValueError:
            shown = value
        return f"{scheme} has an AUM of {shown}."
    return fact.raw_text.rstrip(".") + "."


REFUSALS: dict[Intent, str] = {
    Intent.REFUSE_ADVICE: (
        "I can only share factual information from the official HDFC scheme pages "
        "and can't give investment advice or recommendations."
    ),
    Intent.REFUSE_PERFORMANCE: (
        "I can't provide returns, performance forecasts, portfolio holdings or comparisons. "
        "I can only share factual scheme details from the official HDFC pages and documents."
    ),
    Intent.REFUSE_PII: (
        "I can't accept or use personal or account details. "
        "Please ask a factual question about an HDFC scheme instead."
    ),
    Intent.REFUSE_INJECTION: (
        "I answer only factual questions about the HDFC schemes in my corpus."
    ),
    Intent.OUT_OF_CORPUS: (
        "That appears to be outside the HDFC schemes and documents I can answer from, "
        "so I don't have a verified answer."
    ),
}

CLARIFY = (
    "Which scheme do you mean: HDFC Large Cap Fund, HDFC Flexi Cap Fund, "
    "HDFC ELSS Tax Saver Fund, HDFC Mid Cap Fund, or HDFC Small Cap Fund? "
    'You can also say "all".'
)
INSUFFICIENT = "I couldn't find that in the official HDFC pages and documents I cover."

AGGREGATE_LABELS: dict[str, str] = {
    "expense_ratio": "expense ratios",
    "exit_load": "exit loads",
    "min_sip": "minimum SIPs",
    "min_lumpsum": "minimum lumpsum investments",
    "lock_in": "lock-in periods",
    "riskometer": "riskometer ratings",
    "benchmark": "benchmarks",
    "category": "categories",
    "plan_option": "plans",
    "aum": "AUMs",
    "fund_manager": "fund managers",
    "investment_objective": "investment objectives",
    "fund_house": "fund houses",
    "launch_date": "launch dates",
    "registrar_agent": "registrars",
    "portfolio_turnover": "portfolio turnovers",
    "min_withdrawal": "minimum withdrawals",
    "stamp_duty": "stamp duty",
}


def _short_scheme(fact: Fact) -> str:
    name = fact.scheme or fact.doc_id
    if name.startswith("HDFC "):
        name = name[5:]
    if name.endswith(" Fund"):
        name = name[:-5]
    return name


def _aggregate_value(fact: Fact) -> str:
    value = fact.value.strip()
    if fact.field == "expense_ratio":
        return f"{value}%"
    if fact.field in {"min_sip", "min_lumpsum", "min_withdrawal"}:
        return f"₹{value}"
    if fact.field == "aum":
        try:
            return f"₹{float(value):,.2f} Cr"
        except ValueError:
            return value
    if fact.field == "lock_in" and value.lower().startswith("no lock"):
        return "no lock-in"
    return value.rstrip(".")


def compose_aggregate_sentence(facts: tuple[Fact, ...]) -> str:
    if not facts:
        return INSUFFICIENT
    label = AGGREGATE_LABELS.get(facts[0].field, facts[0].field.replace("_", " "))
    items = "; ".join(
        f"{_short_scheme(fact)} — {_aggregate_value(fact)}" for fact in facts
    )
    return f"Across the HDFC schemes I cover, the {label} are: {items}."


def _complete_prose(messages: list[dict[str, str]], settings: Settings) -> str:
    """Single non-streaming completion. Monkeypatched in unit tests."""
    if not settings.groq_api_key:
        raise RuntimeError("GROQ_API_KEY is not configured")
    from groq import Groq

    import random
    import time

    client = Groq(api_key=settings.groq_api_key)
    for attempt in range(2):
        try:
            response = client.chat.completions.create(
                model=settings.groq_model,
                messages=messages,
                temperature=0.1,
                max_tokens=160,
            )
            return (response.choices[0].message.content or "").strip()
        except Exception as exc:  # noqa: BLE001 - retry only rate limits
            if "429" not in str(exc) or attempt == 1:
                raise
            time.sleep(0.3 + random.random() * 0.3)
    return ""


def _extractive_fallback(ev: Evidence, limit: int = 2) -> str:
    from generation.verifier import split_sentences

    if ev.fact is not None:
        return compose_fact_sentence(ev.fact)
    for chunk in ev.chunks:
        sentences = split_sentences(chunk.text)
        if sentences:
            return " ".join(sentences[:limit])
    return INSUFFICIENT


def _word_chunks(text: str, size: int = 6) -> Iterator[str]:
    words = re.findall(r"\S+\s*", text)
    for start in range(0, len(words), size):
        yield "".join(words[start : start + size])


def _body(q: Query, ev: Evidence, settings: Settings) -> tuple[str, str]:
    if ev.kind == "aggregate" and ev.facts:
        text = compose_aggregate_sentence(ev.facts)
        ok, cleaned, reason = verify(text, ev, settings)
        return (cleaned if ok else text), ("aggregate" if ok else reason)

    if ev.kind == "fact" and ev.fact is not None:
        text = compose_fact_sentence(ev.fact)
        ok, cleaned, reason = verify(text, ev, settings)
        return (cleaned if ok else text), reason

    if ev.kind == "prose":
        try:
            raw = _complete_prose(build_messages(q.text, ev), settings)
        except Exception:  # noqa: BLE001 - fall back to a deterministic answer
            return _extractive_fallback(ev), "llm_unavailable"
        raw = THINK_RE.sub("", raw).strip()
        ok, cleaned, reason = verify(raw, ev, settings, user_text=q.text)
        if not ok:
            return _extractive_fallback(ev), reason
        return cleaned, reason

    if ev.kind == "clarify":
        return CLARIFY, "clarify"
    if ev.kind == "refusal":
        return REFUSALS.get(q.intent, REFUSALS[Intent.OUT_OF_CORPUS]), "refusal"
    return INSUFFICIENT, ev.reason or "insufficient"


def iter_answer(
    q: Query, ev: Evidence, settings: Settings
) -> Iterator[tuple[str, dict[str, Any]]]:
    body, reason = _body(q, ev, settings)

    for delta in _word_chunks(body):
        yield "token", {"delta": delta}

    yield "meta", {
        "kind": ev.kind,
        "intent": q.intent.value,
        "scheme_id": q.scheme_id,
        "field": q.field,
        "confidence": ev.confidence,
        "verification": reason,
    }

    if ev.source_url:
        # Validate by what the URL actually is, not by the answer kind:
        # insufficient answers cite an allowlisted corpus page (the AMC
        # overview), which is not one of the educational-link-only refusals.
        educational = is_educational(ev.source_url, settings)
        validated = validate_source(ev.source_url, settings, educational=educational)
        yield "source", {
            "name": ev.source_name,
            "url": validated,
            "snapshot_date": ev.snapshot_date.isoformat() if ev.snapshot_date else None,
        }
