"""STAGE 1b — LOADING: HTML -> Document (structured payload + readable sections).

Facts come from the page's embedded ``__NEXT_DATA__`` JSON (exact values).
Prose sections come from the rendered DOM, so the explainer text ("exit load is
a fee payable...") can be retrieved and quoted. Nothing outside the page is used.
"""

from __future__ import annotations

import hashlib
import json
import re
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


def parse(raw: RawPage, spec: DocSpec) -> Document:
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
