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
        assert fetch(spec, settings, offline=True).html


def test_facts_json_is_deterministic(tmp_path: Path) -> None:
    from ingest import pipeline

    settings = load_settings()
    pipeline.run_load(settings, offline=True)
    first = (Path(__file__).resolve().parents[1] / "data" / "facts.json").read_bytes()
    pipeline.run_load(settings, offline=True)
    second = (Path(__file__).resolve().parents[1] / "data" / "facts.json").read_bytes()
    assert first == second
