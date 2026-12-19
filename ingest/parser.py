"""STAGE 1b — LOADING: HTML -> Document (structured payload + readable sections).

Facts come from the page's embedded ``__NEXT_DATA__`` JSON (exact values).
Prose sections come from the rendered DOM, so the explainer text ("exit load is
a fee payable...") can be retrieved and quoted. Nothing outside the page is used.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from typing import Any

from bs4 import BeautifulSoup

from ingest.config import DocSpec
from ingest.models import Document, RawPage, Section

NEXT_DATA_RE = re.compile(
    r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.DOTALL
)

HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
BLOCK_TAGS = ["h1", "h2", "h3", "h4", "h5", "h6", "p", "li"]

# Chrome/navigation text that must never enter the corpus.
BOILERPLATE = re.compile(
    r"^(download the app|download forms|explore funds|sign in|log ?in|sign up|"
    r"blog|about us|contact us|privacy policy|terms of use|disclaimer|"
    r"follow us|invest in|groww|home|mutual funds|stocks|gold|fixed deposits|"
    r"more|view all|see all|read more|know more|learn more|back|next|share)$",
    re.IGNORECASE,
)

MIN_PARAGRAPH_CHARS = 40
MAX_PARAGRAPH_CHARS = 4000
MIN_SECTION_CHARS = 40


def extract_next_data(html: str) -> dict[str, Any]:
    match = NEXT_DATA_RE.search(html)
    if not match:
        raise ValueError("page has no __NEXT_DATA__ payload")
    return json.loads(match.group(1))


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _sections_from_dom(
    html: str, *, min_paragraph_chars: int = MIN_PARAGRAPH_CHARS
) -> tuple[Section, ...]:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "svg", "iframe", "nav", "footer"]):
        tag.decompose()

    sections: list[Section] = []
    heading = "Overview"
    buffer: list[str] = []
    order = 0

    def flush() -> None:
        nonlocal order, buffer
        text = " ".join(buffer).strip()
        if len(text) >= MIN_SECTION_CHARS:
            sections.append(Section(heading=heading, order=order, text=text))
            order += 1
        buffer = []

    for element in soup.find_all(BLOCK_TAGS):
        text = _clean(element.get_text(" ", strip=True))
        if not text or BOILERPLATE.match(text):
            continue
        if element.name in HEADING_TAGS:
            flush()
            heading = text[:120]
            continue
        if len(text) < min_paragraph_chars:
            continue
        buffer.append(text[:MAX_PARAGRAPH_CHARS])

    flush()
    return tuple(sections)


# --- PDF safety filters -----------------------------------------------------
# Performance / returns / NAV / holdings lines never enter the corpus.
UNSAFE_PDF_RE = re.compile(
    r"\breturns?\b|\bcagr\b|\bxirr\b|\bnav\b|\bperformance\b|\boutperform\w*|"
    r"\bsharpe\b|\bbeta\b|\balpha\b|\bstandard deviation\b|\btracking error\b|"
    r"\bsortino\b|\bsince inception\b|\bcompounded\b|\bannuali[sz]ed\b|"
    r"\babsolute return\w*|\blast (?:1|one|[2-9]|[1-9]\d) (?:year|month|week|day)s?\b|"
    r"\bportfolio data\b|\btop 10 holdings\b|\bholdings?\b|\bsector allocation\b|"
    r"\bwhat'?s in\b|\bwhat'?s out\b|\bincreased exposure\b|\bdecreased exposure\b|"
    r"\brisk ratio\b|\bvolatility\b|\bmarket review\b|\bmarket outlook\b|"
    r"\bcompare\b|\bcomparison\b|\bvs\.?\b|% to nav\b|\bnav per unit\b|"
    r"\bprofit\b|\bgains?\b|\bdividend yield\b",
    re.IGNORECASE,
)
PURE_NUMERIC_LINE_RE = re.compile(r"^[\s\d.,%()₹+\-–—/*:]*$")
SAFE_FACT_LINE_RE = re.compile(
    r"expense ratio|exit load|fund manager|minimum (?:application|investment|additional|redemption|sip|lump|switch)|"
    r"inception|allotment date|benchmark|category of scheme|registrar|investment objective|riskometer|"
    r"portfolio turnover|stamp duty|fund house|trustee|scheme type|plan and option|"
    r"^(?:regular|direct)(?:\s+plan)?\s*[:\-–]\s*[\d.]+%|"
    r"\bopen[- ]ended\b|\bRs\.?\s*[\d,]|\b₹\s*[\d,]|"
    r"^(?:BSE|NIFTY|S&P|CRISIL|FTSE|MSCI)\b|"
    r"\b(?:large cap|largecap|flexi cap|mid cap|small cap|elss|tax saver)\b.*\bfund\b|"
    r"\bvery high risk\b|\bhigh risk\b|\bmoderately high\b|\bmoderate risk\b|\blow risk\b|"
    r"^sip amount\b|^lump ?sum\b|^assets under management\b|\baum\b|"
    r"^hdfc\b.*\bfund\b",
    re.IGNORECASE,
)
SAFE_LINE_KINDS = frozenset(
    {"fund_facts", "leaflet", "factsheet", "index_factsheet"}
)


def _safe_lines(text: str, *, whitelist: bool) -> list[str]:
    kept: list[str] = []
    context = 0
    for raw_line in text.splitlines():
        line = " ".join(raw_line.split())
        if not line:
            context = 0
            continue
        if PURE_NUMERIC_LINE_RE.match(line) or UNSAFE_PDF_RE.search(line):
            continue
        if whitelist:
            if SAFE_FACT_LINE_RE.search(line):
                kept.append(line)
                context = 2
            elif context > 0 and len(line) >= 3:
                kept.append(line)
                context -= 1
        elif len(line) >= 12:
            kept.append(line)
    return kept


def _drop_unsafe_sentences(text: str) -> str:
    parts = re.split(r"(?<=[.!?])\s+", text)
    kept = [part for part in parts if part.strip() and not UNSAFE_PDF_RE.search(part)]
    return " ".join(kept)


def _small_cap_ssd_payload(text: str) -> dict[str, Any]:
    """Deterministic parse of HDFC Small Cap Fund's official SSD."""
    flat = re.sub(r"\s+", " ", text)

    def grab(pattern: str) -> str | None:
        match = re.search(pattern, flat, re.IGNORECASE)
        if not match:
            return None
        value = match.group(1).strip()
        # PDF text extraction can append a footnote number; keep 4-digit years.
        if not re.search(r"\b(?:19|20)\d{2}$", value):
            value = re.sub(r"\s+\d+$", "", value)
        return value.strip()

    exit_match = re.search(
        r"an Exit Load of ([\d.]+)% is payable if Units are redeemed/switched-out "
        r"within (\d+) year",
        flat,
        re.IGNORECASE,
    )
    exit_load = None
    if exit_match:
        pct = f"{float(exit_match.group(1)):g}"
        years = int(exit_match.group(2))
        exit_load = (
            f"{pct}% if redeemed within {years} year" + ("s" if years != 1 else "")
        )

    managers_raw = grab(r"Fund Manager Name (.*?) Fund Manager Type") or ""
    managers = []
    for item in managers_raw.split(","):
        name = re.sub(r"^\s*FM\s*\d+\s*-\s*", "", item)
        name = re.sub(r"^(?:Mr\.?|Ms\.?|Mrs\.?)\s*", "", name, flags=re.IGNORECASE)
        name = " ".join(name.replace("Mr.", " ").replace("Mr ", " ").split())
        if name:
            managers.append(name)

    exit_number = grab(r"Minimum Redemption Amount in\s+Rs\.\s+Rs\.([\d,]+)")
    if exit_number is None:
        exit_number = grab(r"Minimum Redemption Amount in Rs\. Rs\.([\d,]+)")

    objective = grab(
        r"Description, Objective of the scheme\s+(To provide .*?Small-Cap companies\.)"
    )
    payload: dict[str, Any] = {
        "exit_load": exit_load,
        "min_sip_investment": grab(r"For SIP DSIP, WSIP, MSIP\s*-\s*Rs\.?\s*([\d,]+)"),
        "min_investment_amount": grab(r"Minimum Application Amount\s+Rs\.?\s*([\d,]+)"),
        "min_withdrawal": exit_number,
        "lock_in": {},
        "return_stats": [{"risk": grab(r"Riskometer \(as on Date\) (.+?) Risk")}],
        "benchmark_name": grab(
            r"Benchmark \(Tier 1\) (.*?) Benchmark \(Tier 2\)"
        ),
        "sub_category": grab(
            r"Category as Per SEBI Categorization Circular (.*?) Potential Risk Class"
        ),
        "description": objective,
        "fund_manager": ", ".join(managers) if managers else None,
        "fund_house": "HDFC Mutual Fund",
        "launch_date": grab(r"Allotment Date ([A-Z][a-z]+ \d{1,2}, \d{4})"),
        "registrar_agent": grab(r"\bRegistrar (.*?) RTA Code"),
        "plan_type": "Direct",
        "scheme_type": "Growth",
    }
    # Clean numeric strings into ints where the extractor expects numbers.
    for key in ("min_sip_investment", "min_investment_amount", "min_withdrawal"):
        if isinstance(payload.get(key), str):
            digits = re.sub(r"[^\d]", "", payload[key])
            payload[key] = int(digits) if digits else None
    if isinstance(payload.get("return_stats"), list):
        risk = payload["return_stats"][0].get("risk")
        payload["return_stats"] = [{"risk": risk}] if risk else []
    return payload


def _parse_pdf(raw: RawPage, spec: DocSpec) -> Document:
    import pymupdf

    if not raw.pdf_bytes:
        raise ValueError(f"{spec.id}: PDF bytes missing")
    whitelist = (spec.doc_kind or "") in SAFE_LINE_KINDS
    pdf = pymupdf.open(stream=raw.pdf_bytes, filetype="pdf")
    sections: list[Section] = []
    full_text_pages: list[str] = []
    order = 0
    try:
        for page_index, page in enumerate(pdf):
            page_text = page.get_text("text")
            full_text_pages.append(page_text)
            lines = _safe_lines(page_text, whitelist=whitelist)
            text = _drop_unsafe_sentences(" ".join(lines).strip())
            if len(text) >= 40:
                sections.append(
                    Section(heading=f"Page {page_index + 1}", order=order, text=text)
                )
                order += 1
    finally:
        pdf.close()

    payload: Any = {}
    if spec.is_scheme and spec.doc_kind == "ssd":
        payload = _small_cap_ssd_payload("\n".join(full_text_pages))
    if not sections and not (spec.is_scheme and payload):
        raise ValueError(f"{spec.id}: no safe readable text found in PDF")

    content_hash = hashlib.sha256(
        "\n".join(s.text for s in sections).encode("utf-8")
    ).hexdigest()
    snapshot_date: date = spec.source_date or raw.fetched_at.date()
    return Document(
        doc_id=spec.id,
        url=spec.url,
        page_type=spec.page_type,
        title=spec.scheme or spec.name,
        snapshot_date=snapshot_date,
        sections=tuple(sections),
        raw_html_path=raw.path,
        content_hash=content_hash,
        payload=payload,
    )


def parse(raw: RawPage, spec: DocSpec) -> Document:
    if spec.is_pdf:
        return _parse_pdf(raw, spec)

    payload = extract_next_data(raw.html)

    if spec.page_type == "scheme":
        data = payload.get("props", {}).get("pageProps", {}).get("mfServerSideData")
        if not isinstance(data, dict):
            raise ValueError(f"{spec.id}: mfServerSideData missing from page payload")
        title = str(data.get("scheme_name") or spec.name)
        structured: Any = data
    elif spec.page_type == "amc_overview":
        blocks = payload.get("props", {}).get("pageProps", {}).get("amcMainPageData")
        if not isinstance(blocks, list) or len(blocks) < 3:
            raise ValueError(f"{spec.id}: amcMainPageData missing from page payload")
        title = str(blocks[1].get("contentList", [{}])[0].get("title") or spec.name)
        structured = blocks
    elif spec.page_type == "help":
        # Help articles have no scheme/AMC payload; their answer is the DOM text.
        title = spec.name
        structured = {}
    else:
        raise ValueError(f"unsupported page_type: {spec.page_type}")

    min_chars = 4 if spec.page_type == "help" else MIN_PARAGRAPH_CHARS
    sections = _sections_from_dom(raw.html, min_paragraph_chars=min_chars)
    if not sections:
        raise ValueError(f"{spec.id}: no readable sections found")

    content_hash = hashlib.sha256(
        "\n".join(s.text for s in sections).encode("utf-8")
    ).hexdigest()

    return Document(
        doc_id=spec.id,
        url=spec.url,
        page_type=spec.page_type,
        title=title,
        snapshot_date=raw.fetched_at.date(),
        sections=sections,
        raw_html_path=raw.path,
        content_hash=content_hash,
        payload=structured,
    )
