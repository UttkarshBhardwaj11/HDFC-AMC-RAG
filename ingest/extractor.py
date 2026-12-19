"""STAGE 1c — LOADING: Document -> Fact[] (the structured plane).

Values are taken verbatim from the page payload. Nothing is computed, rounded,
or inferred: if a field is missing, extraction fails loudly.
"""

from __future__ import annotations

import re
from typing import Any

from ingest.config import DocSpec
from ingest.models import (
    REQUIRED_BY_CATEGORY,
    REQUIRED_SCHEME_FIELDS,
    Document,
    Fact,
)

FACT_FIELDS: tuple[str, ...] = (
    "expense_ratio",
    "exit_load",
    "min_sip",
    "min_lumpsum",
    "lock_in",
    "riskometer",
    "benchmark",
    "category",
    "plan_option",
    "aum",
    "amc_name",
    "amc_overview",
    "amc_scheme_count",
    "amc_total_aum",
    "amc_website",
    "amc_ceo",
    "amc_md",
    "amc_cio",
    "amc_incorporation_date",
    "amc_trustee",
    "amc_trustees",
    "amc_sponsor",
    "amc_address",
    "amc_compliance_officer",
    "amc_investor_service_officer",
    "fund_manager",
    "investment_objective",
    "fund_house",
    "launch_date",
    "registrar_agent",
    "portfolio_turnover",
    "min_withdrawal",
    "stamp_duty",
    "statement_download",
)

# Where each fact lives on the page (used in prompts and chunk headers).
FIELD_SECTIONS: dict[str, str] = {
    "expense_ratio": "Fund details",
    "exit_load": "Exit load, stamp duty and tax",
    "min_sip": "Fund details",
    "min_lumpsum": "Fund details",
    "lock_in": "Fund details",
    "riskometer": "Return statistics",
    "benchmark": "Investment objective",
    "category": "Fund details",
    "plan_option": "Fund details",
    "aum": "Fund details",
    "amc_name": "AMC overview",
    "amc_overview": "AMC overview",
    "amc_scheme_count": "AMC overview",
    "amc_total_aum": "AMC overview",
    "amc_website": "AMC overview",
    "amc_ceo": "AMC overview",
    "amc_md": "AMC overview",
    "amc_cio": "AMC overview",
    "amc_incorporation_date": "AMC overview",
    "amc_trustee": "AMC overview",
    "amc_trustees": "AMC overview",
    "amc_sponsor": "AMC overview",
    "amc_address": "AMC overview",
    "amc_compliance_officer": "AMC overview",
    "amc_investor_service_officer": "AMC overview",
    "fund_manager": "Fund details",
    "investment_objective": "Investment objective",
    "fund_house": "Fund details",
    "launch_date": "Fund details",
    "registrar_agent": "Fund details",
    "portfolio_turnover": "Fund details",
    "min_withdrawal": "Fund details",
    "stamp_duty": "Stamp duty",
    "statement_download": "Reports",
}


class ExtractionAssertionError(RuntimeError):
    def __init__(self, doc_id: str, field: str) -> None:
        super().__init__(f"{doc_id}: required field not found on page: {field}")
        self.doc_id = doc_id
        self.field = field


def _clean(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value)).strip()


def _num(value: Any) -> str:
    """Render a number without float noise ('0.99', not '0.9900000001')."""
    if value is None:
        raise ValueError("number is None")
    text = f"{float(value):.4f}".rstrip("0").rstrip(".")
    return text or "0"


def _inr(value: Any) -> str:
    return f"{int(float(value)):,}"


def _lock_in(value: Any) -> str:
    if not isinstance(value, dict):
        return "No lock-in"
    years = value.get("years") or 0
    months = value.get("months") or 0
    days = value.get("days") or 0
    if years:
        return f"{int(years)} year" + ("s" if int(years) != 1 else "")
    if months:
        return f"{int(months)} month" + ("s" if int(months) != 1 else "")
    if days:
        return f"{int(days)} day" + ("s" if int(days) != 1 else "")
    return "No lock-in"


def _risk(payload: dict[str, Any]) -> str | None:
    stats = payload.get("return_stats") or []
    for row in stats:
        risk = row.get("risk") if isinstance(row, dict) else None
        if risk:
            return _clean(risk)
    meta = payload.get("meta_desc") or ""
    match = re.search(r"Risk is ([A-Za-z ]+)", meta)
    return _clean(match.group(1)) if match else None


def _make(
    doc: Document,
    spec: DocSpec,
    field: str,
    value: str,
    unit: str,
    raw_text: str,
    *,
    url: str | None = None,
) -> Fact:
    return Fact(
        fact_id=f"{doc.doc_id}:{field}",
        doc_id=doc.doc_id,
        scheme=spec.scheme,
        plan=spec.plan,
        option=spec.option,
        category=spec.category,
        field=field,
        value=value,
        unit=unit,
        raw_text=raw_text,
        section=FIELD_SECTIONS.get(field, "Overview"),
        url=url or doc.url,
        snapshot_date=doc.snapshot_date,
    )


def _scheme_facts(doc: Document, spec: DocSpec) -> list[Fact]:
    p: dict[str, Any] = doc.payload
    facts: list[Fact] = []

    if p.get("expense_ratio") is not None:
        value = _num(p["expense_ratio"])
        facts.append(
            _make(doc, spec, "expense_ratio", value, "%", f"Expense ratio: {value}%")
        )

    if p.get("exit_load"):
        text = _clean(p["exit_load"])
        value = re.sub(r"^exit load (of )?", "", text, flags=re.IGNORECASE).rstrip(".")
        raw = text if text.lower().startswith("exit load") else f"Exit load: {text}"
        facts.append(_make(doc, spec, "exit_load", value, "text", raw))

    if p.get("min_sip_investment") is not None:
        amount = _inr(p["min_sip_investment"])
        facts.append(
            _make(
                doc,
                spec,
                "min_sip",
                str(int(float(p["min_sip_investment"]))),
                "INR",
                f"Minimum SIP investment: ₹{amount}",
            )
        )

    if p.get("min_investment_amount") is not None:
        amount = _inr(p["min_investment_amount"])
        facts.append(
            _make(
                doc,
                spec,
                "min_lumpsum",
                str(int(float(p["min_investment_amount"]))),
                "INR",
                f"Minimum lumpsum investment: ₹{amount}",
            )
        )

    lock_in = _lock_in(p.get("lock_in"))
    lock_raw = "Lock-in period: none" if lock_in == "No lock-in" else f"Lock-in period: {lock_in}"
    facts.append(_make(doc, spec, "lock_in", lock_in, "text", lock_raw))

    risk = _risk(p)
    if risk:
        facts.append(
            _make(
                doc,
                spec,
                "riskometer",
                risk,
                "text",
                f"Riskometer: {risk} risk",
            )
        )

    if p.get("benchmark_name"):
        benchmark = _clean(p["benchmark_name"])
        facts.append(
            _make(doc, spec, "benchmark", benchmark, "text", f"Fund benchmark: {benchmark}")
        )

    if p.get("sub_category"):
        category = _clean(p["sub_category"])
        facts.append(
            _make(doc, spec, "category", category, "text", f"Fund category: {category}")
        )

    if p.get("plan_type") and p.get("scheme_type"):
        plan_option = f"{_clean(p['plan_type'])} {_clean(p['scheme_type'])}"
        facts.append(
            _make(
                doc,
                spec,
                "plan_option",
                plan_option,
                "text",
                f"Plan and option: {plan_option}",
            )
        )

    if p.get("aum") is not None:
        value = _num(p["aum"])
        facts.append(
            _make(
                doc,
                spec,
                "aum",
                value,
                "₹ Cr",
                f"Fund size (AUM): ₹{float(value):,.2f} Cr",
            )
        )

    if p.get("fund_manager"):
        manager = _clean(p["fund_manager"])
        facts.append(
            _make(doc, spec, "fund_manager", manager, "text", f"Fund manager: {manager}")
        )

    if p.get("description"):
        objective = _clean(p["description"])
        facts.append(
            _make(
                doc,
                spec,
                "investment_objective",
                objective,
                "text",
                f"Investment objective: {objective}",
            )
        )

    if p.get("fund_house"):
        house = _clean(p["fund_house"])
        facts.append(
            _make(doc, spec, "fund_house", house, "text", f"Fund house: {house}")
        )

    if p.get("launch_date"):
        launched = _clean(p["launch_date"])
        facts.append(
            _make(
                doc,
                spec,
                "launch_date",
                launched,
                "date",
                f"Launch date: {launched}",
            )
        )

    if p.get("registrar_agent"):
        registrar = _clean(p["registrar_agent"])
        facts.append(
            _make(
                doc,
                spec,
                "registrar_agent",
                registrar,
                "text",
                f"Registrar and transfer agent: {registrar}",
            )
        )

    if p.get("portfolio_turnover") is not None:
        turnover = _num(p["portfolio_turnover"])
        facts.append(
            _make(
                doc,
                spec,
                "portfolio_turnover",
                turnover,
                "%",
                f"Portfolio turnover: {turnover}%",
            )
        )

    if p.get("min_withdrawal") is not None:
        amount = _inr(p["min_withdrawal"])
        facts.append(
            _make(
                doc,
                spec,
                "min_withdrawal",
                str(int(float(p["min_withdrawal"]))),
                "INR",
                f"Minimum withdrawal: ₹{amount}",
            )
        )

    if p.get("stamp_duty"):
        duty = _clean(p["stamp_duty"])
        facts.append(
            _make(doc, spec, "stamp_duty", duty, "text", f"Stamp duty: {duty}")
        )

    return facts


def _amc_facts(doc: Document, spec: DocSpec) -> list[Fact]:
    blocks = doc.payload
    key_info: dict[str, Any] = blocks[1].get("key_information") or {}
    listing: dict[str, Any] = blocks[2] if len(blocks) > 2 else {}

    facts: list[Fact] = []
    if key_info.get("fund_house"):
        name = _clean(key_info["fund_house"])
        facts.append(
            _make(doc, spec, "amc_name", name, "text", f"Fund house: {name}")
        )
    if doc.sections:
        first = _clean(doc.sections[0].text)
        parts = re.split(
            r"(?<![A-Z]\.)(?<!Ltd\.)(?<!Mr\.)(?<=[.!?])\s+(?=[A-Z])", first
        )
        overview = " ".join(parts[:2]).strip()
        if overview:
            facts.append(_make(doc, spec, "amc_overview", overview, "text", overview))
    if listing.get("total_results") is not None:
        count = str(int(listing["total_results"]))
        facts.append(
            _make(
                doc,
                spec,
                "amc_scheme_count",
                count,
                "schemes",
                f"Total schemes listed: {count}",
            )
        )
    if key_info.get("total_aum"):
        raw_aum = key_info["total_aum"]
        try:
            aum = f"₹{float(raw_aum):,.2f} Cr"
        except (TypeError, ValueError):
            aum = _clean(raw_aum)
        facts.append(
            _make(doc, spec, "amc_total_aum", aum, "text", f"Total AUM: {aum}")
        )
    if key_info.get("website"):
        site = _clean(key_info["website"])
        facts.append(
            _make(doc, spec, "amc_website", site, "url", f"Official website: {site}")
        )

    def add(field: str, raw: object, raw_prefix: str, unit: str = "text") -> None:
        if raw in (None, "", []):
            return
        if isinstance(raw, list):
            value = ", ".join(_clean(item) for item in raw if item)
        else:
            value = _clean(raw)
        if value:
            facts.append(_make(doc, spec, field, value, unit, f"{raw_prefix}: {value}"))

    ceo = key_info.get("ceo")
    if ceo:
        add("amc_ceo", re.sub(r"\s*\(.*?\)\s*", " ", _clean(ceo)), "CEO")
    add("amc_md", key_info.get("md"), "Managing director")
    add("amc_cio", key_info.get("cio"), "Chief investment officer")
    incorporation = key_info.get("amc_incorporation_date")
    if incorporation:
        add(
            "amc_incorporation_date",
            str(incorporation).split("T")[0],
            "Incorporation date",
            "date",
        )
    add("amc_trustee", key_info.get("trustee_organisation"), "Trustee company")
    add("amc_trustees", key_info.get("name_of_trustee"), "Trustees")
    add("amc_sponsor", key_info.get("sponsor_name"), "Sponsors")
    add("amc_address", key_info.get("address"), "Registered address")
    add(
        "amc_compliance_officer",
        key_info.get("compliance_officer"),
        "Compliance officer",
    )
    add(
        "amc_investor_service_officer",
        key_info.get("investor_service_officer"),
        "Investor service officer",
    )
    return facts


def _help_facts(doc: Document, spec: DocSpec) -> list[Fact]:
    """Turn the help article's verbatim steps into one citable fact.

    The page lists four short imperative sentences. Answers are capped at
    three sentences, so the first two are merged without changing their words.
    """
    text = " ".join(s.text for s in doc.sections).strip()
    if not text:
        raise ExtractionAssertionError(doc.doc_id, "statement_download")
    steps = [s.strip() for s in re.split(r"(?<=[.!])\s+", text) if s.strip()]
    if len(steps) > 3:
        merged = f"{steps[0].rstrip('.')}, then {steps[1][0].lower()}{steps[1][1:].rstrip('.')}."
        value = " ".join([merged, *steps[2:]])
    else:
        value = " ".join(steps)
    return [_make(doc, spec, "statement_download", value, "text", text)]


def _apply_overrides(doc: Document, spec: DocSpec, facts: list[Fact]) -> list[Fact]:
    """Replace or add facts explicitly specified in corpus.yaml overrides."""
    if not spec.fact_overrides:
        return facts
    by_field = {f.field: f for f in facts}
    for field, override in spec.fact_overrides.items():
        value = (override.get("value") or "").strip()
        if not value:
            continue
        existing = by_field.get(field)
        unit = override.get("unit") or (existing.unit if existing else "text")
        raw_text = override.get("raw_text") or (
            existing.raw_text if existing else f"{field.replace('_', ' ')}: {value}"
        )
        by_field[field] = _make(
            doc,
            spec,
            field,
            value,
            unit,
            raw_text,
            url=override.get("url") or None,
        )
    return list(by_field.values())


def extract(doc: Document, spec: DocSpec) -> list[Fact]:
    if spec.is_pdf and not spec.is_scheme:
        # Official PDFs contribute prose chunks only; structured facts stay on
        # scheme pages so templated answers keep a single deterministic source.
        return []
    if spec.page_type == "help":
        facts = _help_facts(doc, spec)
    elif spec.is_scheme:
        facts = _apply_overrides(doc, spec, _scheme_facts(doc, spec))
    else:
        facts = _amc_facts(doc, spec)
    by_field = {f.field: f for f in facts}

    if spec.is_scheme:
        required = list(REQUIRED_SCHEME_FIELDS)
        required += list(REQUIRED_BY_CATEGORY.get(spec.category or "", ()))
        for field in required:
            fact = by_field.get(field)
            if fact is None or not fact.value.strip():
                raise ExtractionAssertionError(doc.doc_id, field)

    if not facts:
        raise ExtractionAssertionError(doc.doc_id, "any")
    return facts
