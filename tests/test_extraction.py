"""P1 gate: extraction is correct against docs/corpus-truth.csv and fails loudly."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from ingest.config import RAW_DIR, load_settings
from ingest.extractor import ExtractionAssertionError, extract
from ingest.loader import fetch
from ingest.parser import parse

TRUTH = Path(__file__).resolve().parents[1] / "docs" / "corpus-truth.csv"


def _truth_rows() -> list[dict[str, str]]:
    with TRUTH.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _facts_for(doc_id: str) -> dict[str, str]:
    settings = load_settings()
    spec = settings.doc(doc_id)
    doc = parse(fetch(spec, settings, offline=True), spec)
    return {f.field: f.value for f in extract(doc, spec)}


@pytest.mark.parametrize("row", _truth_rows(), ids=lambda r: f"{r['scheme_id']}:{r['field']}")
def test_extracted_fact_matches_truth(row: dict[str, str]) -> None:
    facts = _facts_for(row["scheme_id"])
    assert row["field"] in facts, f"{row['scheme_id']} missing {row['field']}"
    got = facts[row["field"]]
    expected = row["value"]
    if row["field"] == "exit_load":
        assert got.lower().startswith(expected.lower().rstrip("."))
    else:
        assert got == expected, f"{row['scheme_id']}.{row['field']}: {got!r} != {expected!r}"


def test_all_required_fields_present_for_every_scheme() -> None:
    settings = load_settings()
    required = {
        "expense_ratio",
        "exit_load",
        "min_sip",
        "riskometer",
        "benchmark",
        "lock_in",
        "category",
        "plan_option",
        "aum",
        "fund_manager",
    }
    for spec in settings.scheme_docs:
        facts = _facts_for(spec.id)
        assert required <= set(facts), f"{spec.id} missing {required - set(facts)}"


def test_facts_carry_provenance() -> None:
    settings = load_settings()
    spec = settings.doc("hdfc_elss")
    doc = parse(fetch(spec, settings, offline=True), spec)
    for fact in extract(doc, spec):
        assert fact.url == spec.url
        assert fact.raw_text
        assert fact.snapshot_date == doc.snapshot_date
        assert fact.fact_id == f"{doc.doc_id}:{fact.field}"


def test_amc_facts() -> None:
    facts = _facts_for("amc_hdfc")
    assert facts["amc_name"] == "HDFC Mutual Fund"
    assert int(facts["amc_scheme_count"]) > 0
    assert "largest mutual fund" in facts["amc_overview"]
    assert facts["amc_ceo"] == "Navneet Munot"
    assert facts["amc_incorporation_date"] == "1999-12-10"
    assert "Vimal Bhandari" in facts["amc_trustees"]
    assert facts["amc_total_aum"].startswith("₹933,671.14")
    assert facts["amc_cio"].startswith("Head – Equities")


def test_missing_expense_ratio_fails_loudly() -> None:
    from ingest.models import RawPage

    settings = load_settings()
    spec = settings.doc("hdfc_elss")
    raw = fetch(spec, settings, offline=True)
    broken = raw.html.replace('"expense_ratio":"1.18"', '"expense_ratio_missing":"1.18"')
    assert broken != raw.html

    broken_raw = RawPage(
        doc_id=raw.doc_id,
        url=raw.url,
        html=broken,
        fetched_at=raw.fetched_at,
        sha256=raw.sha256,
        status=raw.status,
        path=raw.path,
    )
    doc = parse(broken_raw, spec)
    with pytest.raises(ExtractionAssertionError, match="expense_ratio"):
        extract(doc, spec)


def test_offline_never_touches_network(monkeypatch: pytest.MonkeyPatch) -> None:
    import httpx

    def boom(*args, **kwargs):  # pragma: no cover - must never run
        raise AssertionError("network used while offline")

    monkeypatch.setattr(httpx.Client, "get", boom)
    settings = load_settings()
    for spec in settings.docs:
        raw = fetch(spec, settings, offline=True)
        assert raw.html or raw.pdf_bytes


def test_facts_json_is_deterministic(tmp_path: Path) -> None:
    from ingest import pipeline

    settings = load_settings()
    pipeline.run_load(settings, offline=True)
    first = (Path(__file__).resolve().parents[1] / "data" / "facts.json").read_bytes()
    pipeline.run_load(settings, offline=True)
    second = (Path(__file__).resolve().parents[1] / "data" / "facts.json").read_bytes()
    assert first == second


def test_all_pdf_docs_load_and_strip_performance_content() -> None:
    from guardrails.performance import claim_in_output
    from ingest.parser import UNSAFE_PDF_RE

    settings = load_settings()
    pdf_specs = [d for d in settings.docs if d.is_pdf]
    assert len(pdf_specs) == 20
    for spec in pdf_specs:
        doc = parse(fetch(spec, settings, offline=True), spec)
        assert doc.sections, spec.id
        text = " ".join(s.text for s in doc.sections)
        assert not UNSAFE_PDF_RE.search(text), spec.id
        assert not claim_in_output(text), spec.id
        if not spec.is_scheme:
            assert extract(doc, spec) == []


def test_small_cap_facts_come_from_official_hdfc_documents() -> None:
    settings = load_settings()
    spec = settings.doc("hdfc_small_cap")
    facts = {f.field: f for f in extract(parse(fetch(spec, settings, offline=True), spec), spec)}
    assert facts["expense_ratio"].value == "0.76"
    assert facts["expense_ratio"].url.endswith("/mutual-funds/factsheets")
    assert facts["aum"].value == "40825.89"
    assert facts["aum"].url.endswith("/mutual-funds/factsheets")
    assert facts["exit_load"].value == "1% if redeemed within 1 year"
    assert facts["exit_load"].url.endswith("/scheme-summary")
    assert facts["benchmark"].value == "BSE 250 SmallCap (Total Returns Index)"
    assert "Harish Bihani" in facts["fund_manager"].value
    assert facts["category"].value == "Small Cap Fund"
    assert facts["launch_date"].value == "April 03, 2008"
    assert all(f.url.startswith("https://www.hdfcfund.com/") for f in facts.values())


def test_pdf_chunks_use_scheme_bucket_and_official_hub() -> None:
    from ingest.chunker import chunk_document

    settings = load_settings()
    spec = settings.doc("hdfc_small_cap_kim")
    doc = parse(fetch(spec, settings, offline=True), spec)
    chunks = chunk_document(doc, spec, extract(doc, spec))
    assert chunks
    for chunk in chunks:
        assert chunk.metadata["scheme_id"] == "hdfc_small_cap"
        assert chunk.metadata["source_type"] == "pdf"
        assert chunk.metadata["url"] == "https://www.hdfcfund.com/mutual-funds/fund-documents/kim"
        assert "HDFC Small Cap Fund" in chunk.header
