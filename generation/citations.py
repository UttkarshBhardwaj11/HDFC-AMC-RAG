"""STAGE 5b — citation and freshness attachment.

Exactly one official source URL and one freshness line are attached to every
factual answer. The verifier strips model-written links before this runs.
"""

from __future__ import annotations

import re
from urllib.parse import urlsplit

from ingest.config import Settings, assert_allowed, is_educational
from retrieval.retriever import Evidence

URL_RE = re.compile(r"https?://\S+")


def strip_links(text: str) -> str:
    return URL_RE.sub("", text).strip()


def validate_source(url: str, settings: Settings, *, educational: bool = False) -> str:
    if educational:
        if not is_educational(url, settings):
            raise ValueError(f"not an allowlisted educational link: {url}")
    else:
        assert_allowed(url, settings)
    if urlsplit(url).scheme != "https":
        raise ValueError(f"source must use https: {url}")
    return url


def build_full_text(body: str, ev: Evidence) -> str:
    """Rendered answer including its single citation and freshness line."""
    if not ev.source_url or ev.snapshot_date is None:
        return body
    return (
        f"{body}\n\n"
        f"Source: {ev.source_name} — {ev.source_url}\n"
        f"Last updated from sources: {ev.snapshot_date.isoformat()}"
    )
