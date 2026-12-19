"""Shared data models for the ingestion pipeline (stages 1-2)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any


@dataclass(frozen=True, slots=True)
class RawPage:
    doc_id: str
    url: str
    html: str
    fetched_at: datetime
    sha256: str
    status: int
    path: str
    pdf_bytes: bytes | None = None


@dataclass(frozen=True, slots=True)
class Section:
    heading: str
    order: int
    text: str
    tables: tuple[tuple[str, ...], ...] = ()
    key_values: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Document:
    doc_id: str
    url: str
    page_type: str
    title: str
    snapshot_date: date
    sections: tuple[Section, ...]
    raw_html_path: str
    content_hash: str
    # Raw structured payload from __NEXT_DATA__; used by the extractor only,
    # never serialised into data/normalized.
    payload: Any = field(default=None, repr=False, compare=False)


@dataclass(frozen=True, slots=True)
class Fact:
    fact_id: str
    doc_id: str
    scheme: str | None
    plan: str | None
    option: str | None
    category: str | None
    field: str
    value: str
    unit: str
    raw_text: str
    section: str
    url: str
    snapshot_date: date

    def as_dict(self) -> dict[str, str]:
        return {
            "fact_id": self.fact_id,
            "doc_id": self.doc_id,
            "scheme": self.scheme or "",
            "plan": self.plan or "",
            "option": self.option or "",
            "category": self.category or "",
            "field": self.field,
            "value": self.value,
            "unit": self.unit,
            "raw_text": self.raw_text,
            "section": self.section,
            "url": self.url,
            "snapshot_date": self.snapshot_date.isoformat(),
        }


# Fields every scheme document must yield (P1-T7).
REQUIRED_SCHEME_FIELDS: tuple[str, ...] = (
    "expense_ratio",
    "exit_load",
    "min_sip",
    "riskometer",
    "benchmark",
    "fund_manager",
    "investment_objective",
    "fund_house",
    "launch_date",
)

# Fields required only for specific categories.
REQUIRED_BY_CATEGORY: dict[str, tuple[str, ...]] = {
    "elss": ("lock_in",),
}
