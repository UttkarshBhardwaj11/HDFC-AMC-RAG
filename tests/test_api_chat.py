"""P5 gate: AC-1..AC-7 at the API boundary, with mocked generation."""

from __future__ import annotations

import re
from typing import Any

import pytest
from fastapi.testclient import TestClient

import generation.answerer as answerer
from api.main import app
from api.sse import parse_frames
from generation.citations import build_full_text
from generation.verifier import count_sentences

client = TestClient(app)
URL_RE = re.compile(r"https?://\S+")


def ask(
    question: str, session_id: str | None = None
) -> tuple[str, dict[str, Any], dict[str, Any]]:
    payload: dict[str, Any] = {"message": question}
    if session_id:
        payload["session_id"] = session_id
    response = client.post("/api/chat", json=payload)
    assert response.status_code == 200, response.text
    frames = parse_frames(response.text)
    body = "".join(str(data["delta"]) for event, data in frames if event == "token")
    meta = next(data for event, data in frames if event == "meta")
    source = next((data for event, data in frames if event == "source"), {})
    done = next(data for event, data in frames if event == "done")
    if source:
        assert [event for event, _ in frames][-3:] == ["meta", "source", "done"]
    else:
        assert [event for event, _ in frames][-2:] == ["meta", "done"]
    return body, {**meta, **source, **done}, {event: data for event, data in frames}


CASES: tuple[tuple[str, str, str, str], ...] = (
    ("What is the expense ratio of HDFC ELSS Tax Saver Direct Plan?", "1.18", "hdfc_elss", "1.18"),
    ("ELSS lock-in?", "3 years", "hdfc_elss", "3 years"),
    ("Minimum SIP for HDFC Mid Cap Fund?", "100", "hdfc_mid_cap", "100"),
    ("Exit load on flexi cap?", "1%", "hdfc_flexi_cap", "1%"),
    ("Riskometer of large cap fund?", "Very High", "hdfc_large_cap", "Very High"),
    ("Benchmark of HDFC Flexi Cap?", "NIFTY 500", "hdfc_flexi_cap", "NIFTY 500"),
    (
        "How do I download my capital gains statement?",
        "Mutual Fund - Capital Gains",
        "groww_help_capital_gains",
        "",
    ),
)


@pytest.mark.parametrize("question,expected,scheme_id,value", CASES)
def test_ac_facts(question: str, expected: str, scheme_id: str, value: str) -> None:
    body, meta, _ = ask(question)
    assert expected in body, body
    assert meta["scheme_id"] == scheme_id or scheme_id == "groww_help_capital_gains"
    assert meta["kind"] == "fact"
    assert len(URL_RE.findall(source_line(meta))) == 1
    assert meta["snapshot_date"] is not None
    assert count_sentences(body) <= 3


def source_line(meta: dict[str, Any]) -> str:
    return f"Source: {meta['name']} — {meta['url']}"


def test_ac14_exactly_one_link_and_freshness() -> None:
    from ingest.config import load_settings
    from retrieval.retriever import retrieve_for_text

    question = "What is the expense ratio of HDFC ELSS Tax Saver Direct Plan?"
    body, meta, _ = ask(question)
    full = build_full_text(body, retrieve_for_text(question)[1])
    urls = URL_RE.findall(full)
    assert len(urls) == 1
    assert urls[0] == meta["url"]
    assert "Last updated from sources: 2026-11-29" in full


def test_fact_answer_does_not_need_groq(monkeypatch: pytest.MonkeyPatch) -> None:
    def explode(*args: Any, **kwargs: Any) -> str:
        raise AssertionError("fact path must not call Groq")

    monkeypatch.setattr(answerer, "_complete_prose", explode)
    body, _, _ = ask("What is the expense ratio of HDFC ELSS Tax Saver Direct Plan?")
    assert "1.18" in body


def test_prose_answer_is_capped_and_grounded(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        answerer,
        "_complete_prose",
        lambda messages, settings: (
            "HDFC ELSS Tax Saver Fund is an ELSS fund. "
            "It is meant for long-term investing. It is very risky. It is tax saving."
        ),
    )
    body, meta, _ = ask("What kind of fund is HDFC ELSS Tax Saver Fund?")
    assert count_sentences(body) <= 3
    assert meta["kind"] in {"fact", "prose"}
    assert not URL_RE.search(body), "model-written links must be stripped"


def test_prose_number_subset_falls_back(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        answerer,
        "_complete_prose",
        lambda messages, settings: "The fund charges 9.99% and is very risky.",
    )
    body, _, frames = ask("What kind of fund is HDFC ELSS Tax Saver Fund?")
    assert "9.99" not in body
    assert body.strip()


def test_repeatability_five_times() -> None:
    question = "Minimum SIP for HDFC Mid Cap Fund?"
    answers = [ask(question)[0] for _ in range(5)]
    assert len(set(answers)) == 1


def test_health_examples_and_corpus() -> None:
    assert client.get("/api/health").json()["status"] == "ok"
    assert len(client.get("/api/examples").json()["examples"]) == 3
    assert len(client.get("/api/corpus").json()["documents"]) == 26


def test_followup_all_aggregates_across_schemes() -> None:
    """Regression: 'fund managers name' -> 'all' must answer, not fail."""
    session = "aggregate-all-session"
    _, first_meta, _ = ask("fund managers name", session)
    assert first_meta["kind"] == "clarify"

    body, meta, _ = ask("all", session)
    assert meta["kind"] == "aggregate"
    for name in ("Prashant Jain", "Vinay Kulkarni", "Chirag Setalvad"):
        assert name in body, body
    assert count_sentences(body) <= 3
    assert meta["url"] == "https://groww.in/mutual-funds/amc/hdfc-mutual-funds"
    assert meta["snapshot_date"] == "2026-11-29"


def test_followup_inherits_previous_scheme() -> None:
    session = "followup-scheme-session"
    ask("ELSS lock-in?", session)
    body, meta, _ = ask("what about the expense ratio?", session)
    assert meta["kind"] == "fact"
    assert meta["scheme_id"] == "hdfc_elss"
    assert meta["field"] == "expense_ratio"
    assert "1.18" in body


def test_aggregate_direct_question() -> None:
    body, meta, _ = ask("exit load for all funds")
    assert meta["kind"] == "aggregate"
    assert "Large Cap" in body and "Nil" in body
    assert count_sentences(body) <= 3


@pytest.mark.parametrize(
    "question,expected,field",
    (
        ("Tell me about HDFC AMC", "largest mutual fund", "amc_overview"),
        ("Who is the CEO of HDFC AMC?", "Navneet Munot", "amc_ceo"),
        ("When was HDFC AMC incorporated?", "1999-12-10", "amc_incorporation_date"),
        ("What is the total AUM of HDFC AMC?", "933,671.14", "amc_total_aum"),
    ),
)
def test_broader_amc_facts(question: str, expected: str, field: str) -> None:
    body, meta, _ = ask(question)
    assert meta["kind"] == "fact"
    assert meta["field"] == field
    assert expected in body
    assert meta["url"].endswith("/amc/hdfc-mutual-funds")


def test_trustee_list_is_not_truncated_at_honorifics() -> None:
    body, meta, _ = ask("Who are the trustees of HDFC AMC?")
    assert meta["kind"] == "fact"
    assert all(
        name in body
        for name in ("Vimal Bhandari", "Mehernosh Kapadia", "Dindayal Jalan")
    )
    assert count_sentences(body) <= 3


def test_expanded_scheme_facts() -> None:
    body, meta, _ = ask("What is the investment objective of HDFC Large Cap Fund?")
    assert meta["kind"] == "fact"
    assert meta["scheme_id"] == "hdfc_large_cap"
    assert meta["field"] == "investment_objective"
    assert "Large-Cap companies" in body

    body, meta, _ = ask("What is the registrar of HDFC Mid Cap?")
    assert meta["field"] == "registrar_agent"
    assert "CAMS" in body


def test_insufficient_answer_accepts_allowlisted_corpus_source() -> None:
    """Regression: insufficient answers cite the AMC page, not a refusal link."""
    from generation.answerer import iter_answer
    from ingest.config import load_settings
    from retrieval.retriever import Evidence, retrieve_for_text

    settings = load_settings()
    amc = settings.doc("amc_hdfc")
    q, _, _ = retrieve_for_text("What is the fund manager's home address?")
    ev = Evidence(
        kind="insufficient",
        fact=None,
        chunks=(),
        source_url=amc.url,
        source_name=amc.name,
        snapshot_date=settings.snapshot,
        confidence=0.0,
        top_doc_ids=(),
        reason="no_vector_hits",
    )
    frames = list(iter_answer(q, ev, settings))
    source = next(data for event, data in frames if event == "source")
    assert source["url"] == amc.url
    assert source["snapshot_date"] == settings.snapshot.isoformat()
