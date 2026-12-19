"""STAGE 5a — prompt construction.

The system prompt is deliberately restrictive: the model may only restate
supplied context. Every factual claim is checked by the verifier afterwards.
"""

from __future__ import annotations

from retrieval.retriever import Evidence

SYSTEM_PROMPT = """You answer questions about HDFC Mutual Fund schemes using ONLY the context supplied below.
Rules you must obey:
- Use only facts present verbatim in the context. Never estimate, extrapolate or compute.
- Answer in at most 3 short sentences. No preamble, no greeting, no closing offer.
- Do not give investment advice, recommendations, comparisons, forecasts or opinions.
- Never mention returns, performance, NAV, portfolio holdings or sectors.
- Do not write URLs, source names or citation markers. Do not mention this context.
- If the context does not contain the answer, say exactly: I don't have that information."""


def build_context(ev: Evidence) -> str:
    lines: list[str] = []
    index = 1
    if ev.fact is not None:
        lines.append(f"[{index}] (fact) {ev.fact.raw_text} (section: {ev.fact.section})")
        index += 1
    for chunk in ev.chunks:
        label = chunk.chunk_type.upper()
        lines.append(f"[{index}] {label}: {chunk.text} (section: {chunk.section})")
        index += 1
    return "\n".join(lines)


def build_messages(question: str, ev: Evidence) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"Context:\n{build_context(ev)}\n\n"
                f"Question: {question}\n\n"
                "Answer in at most 3 sentences."
            ),
        },
    ]
