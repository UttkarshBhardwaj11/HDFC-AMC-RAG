"""P0 gate: the corpus allowlist is enforced and the five pages are described."""

from __future__ import annotations

from pathlib import Path

import pytest

import ingest.config as config
from ingest.config import (
    ConfigError,
    OutOfAllowlistError,
    assert_allowed,
    is_educational,
    load_settings,
)


def test_corpus_documents_and_schemes() -> None:
    s = load_settings()
    # 6 original HTML pages + 20 unique official HDFC PDF documents.
    assert len(s.docs) == 26
    assert len(s.scheme_docs) == 5
    assert len([d for d in s.docs if d.is_pdf]) == 20
    assert {
        "amc_hdfc",
        "hdfc_large_cap",
        "hdfc_flexi_cap",
        "hdfc_elss",
        "hdfc_mid_cap",
        "hdfc_small_cap",
        "groww_help_capital_gains",
    } <= {d.id for d in s.docs}
    assert {d.scheme for d in s.scheme_docs} == {
        "HDFC Large Cap Fund",
        "HDFC Flexi Cap Fund",
        "HDFC ELSS Tax Saver Fund",
        "HDFC Mid Cap Fund",
        "HDFC Small Cap Fund",
    }


def test_allowlisted_urls_pass_including_trailing_slash() -> None:
    s = load_settings()
    for doc in s.docs:
        assert_allowed(doc.url, s)
        assert_allowed(doc.url + "/", s)


def test_off_allowlist_urls_are_rejected() -> None:
    s = load_settings()
    for bad in (
        "https://groww.in/mutual-funds/hdfc-balanced-advantage-fund-direct-growth",
        "https://groww.in/mutual-funds",
        "https://example.com/hdfc",
        "http://groww.in/mutual-funds/amc/hdfc-mutual-funds",  # scheme differs
    ):
        with pytest.raises(OutOfAllowlistError):
            assert_allowed(bad, s)


def test_scheme_metadata_is_complete() -> None:
    s = load_settings()
    for doc in s.scheme_docs:
        assert doc.scheme and doc.plan == "Direct" and doc.option == "Growth"
        assert doc.category in {"large_cap", "flexi_cap", "elss", "mid_cap", "small_cap"}
        assert doc.aliases, f"{doc.id} has no aliases"


def test_pdf_docs_point_at_official_hdfc_hubs() -> None:
    s = load_settings()
    for doc in s.docs:
        if not doc.is_pdf:
            continue
        assert doc.url.startswith("https://www.hdfcfund.com/")
        assert doc.pdf_file and (Path(__file__).resolve().parents[1] / doc.pdf_file).exists()
        assert doc.source_date is not None


def test_flexi_cap_slug_mismatch_is_documented() -> None:
    s = load_settings()
    flexi = s.doc("hdfc_flexi_cap")
    assert flexi.scheme == "HDFC Flexi Cap Fund"
    assert "hdfc-equity-fund" in flexi.url
    assert "hdfc equity fund" in flexi.aliases


def test_snapshot_and_capabilities() -> None:
    s = load_settings()
    assert s.snapshot.year == 2026
    assert s.capabilities["statement_download"] is True


def test_educational_links_are_separate_from_citations() -> None:
    s = load_settings()
    assert s.educational_links
    assert is_educational(s.educational_links[0], s)
    for link in s.educational_links:
        with pytest.raises(OutOfAllowlistError):
            assert_allowed(link, s)


def test_require_llm_fails_without_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "load_dotenv", lambda *a, **k: None)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(ConfigError, match="GROQ_API_KEY"):
        load_settings(require_llm=True)


def test_ingestion_needs_no_llm_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "load_dotenv", lambda *a, **k: None)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    assert load_settings().groq_api_key is None


def test_duplicate_ids_rejected(tmp_path) -> None:
    corpus = tmp_path / "corpus.yaml"
    corpus.write_text(
        """
version: 1
snapshot: 2026-11-29
documents:
  - {id: a, url: "https://groww.in/a", page_type: scheme, name: A}
  - {id: a, url: "https://groww.in/b", page_type: scheme, name: B}
""",
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="duplicate document ids"):
        load_settings(corpus_path=corpus)


def test_missing_document_fields_rejected(tmp_path) -> None:
    corpus = tmp_path / "corpus.yaml"
    corpus.write_text(
        "version: 1\nsnapshot: 2026-11-29\ndocuments:\n  - {id: a, page_type: scheme}\n",
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="missing"):
        load_settings(corpus_path=corpus)
