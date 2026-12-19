"""STAGE 1a — LOADING: fetch the five allowlisted pages, snapshot them, or read cache.

No crawler, no link following: the list in corpus.yaml is the whole universe.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from ingest.config import (
    RAW_DIR,
    ROOT,
    DocSpec,
    OutOfAllowlistError,
    Settings,
    _norm_url,
    assert_allowed,
    load_settings,
)
from ingest.models import RawPage

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
TIMEOUT_SECONDS = 10.0


def _snapshot_paths(doc_id: str) -> tuple[Path, Path]:
    return RAW_DIR / f"{doc_id}.html", RAW_DIR / f"{doc_id}.meta.json"


def _read_cached(spec: DocSpec) -> RawPage:
    html_path, meta_path = _snapshot_paths(spec.id)
    if not html_path.exists() or not meta_path.exists():
        raise FileNotFoundError(
            f"no cached snapshot for {spec.id}; run without --offline once"
        )
    meta = json.loads(meta_path.read_text(encoding="utf-8-sig"))
    html = html_path.read_text(encoding="utf-8")
    return RawPage(
        doc_id=spec.id,
        url=meta["url"],
        html=html,
        fetched_at=datetime.fromisoformat(meta["fetched_at"]),
        sha256=meta["sha256"],
        status=int(meta["http_status"]),
        path=str(html_path),
    )


def _read_local_pdf(spec: DocSpec) -> RawPage:
    """Read the committed official PDF snapshot (never touches the network)."""
    assert spec.pdf_file
    pdf_path = ROOT / spec.pdf_file
    if not pdf_path.exists():
        raise FileNotFoundError(f"no local PDF for {spec.id}: {pdf_path}")
    content = pdf_path.read_bytes()
    digest = hashlib.sha256(content).hexdigest()
    return RawPage(
        doc_id=spec.id,
        url=spec.url,
        html="",
        fetched_at=datetime.now(timezone.utc),
        sha256=digest,
        status=200,
        path=str(pdf_path),
        pdf_bytes=content,
    )


def fetch(spec: DocSpec, settings: Settings, *, offline: bool = False) -> RawPage:
    """Return a RawPage for ``spec``, from cache when offline."""
    assert_allowed(spec.url, settings)

    if spec.is_pdf:
        return _read_local_pdf(spec)

    if offline:
        return _read_cached(spec)

    import httpx  # imported lazily so offline runs need no network stack

    with httpx.Client(
        timeout=TIMEOUT_SECONDS,
        follow_redirects=True,
        headers={"User-Agent": USER_AGENT, "Accept-Language": "en-IN,en;q=0.9"},
    ) as client:
        response = client.get(spec.url)
        response.raise_for_status()
        if _norm_url(str(response.url)) != _norm_url(spec.url):
            raise OutOfAllowlistError(
                f"{spec.id} redirected off-allowlist: {response.url}"
            )
        html = response.text

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    html_path, meta_path = _snapshot_paths(spec.id)
    html_path.write_text(html, encoding="utf-8", newline="")
    digest = hashlib.sha256(html.encode("utf-8")).hexdigest()
    fetched_at = datetime.now(timezone.utc).isoformat()
    meta_path.write_text(
        json.dumps(
            {
                "url": spec.url,
                "fetched_at": fetched_at,
                "http_status": response.status_code,
                "sha256": digest,
                "bytes": len(html.encode("utf-8")),
            },
            indent=2,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    return RawPage(
        doc_id=spec.id,
        url=spec.url,
        html=html,
        fetched_at=datetime.fromisoformat(fetched_at),
        sha256=digest,
        status=response.status_code,
        path=str(html_path),
    )


def load_all(settings: Settings, *, offline: bool = False) -> list[RawPage]:
    return [fetch(spec, settings, offline=offline) for spec in settings.docs]


def _print_verify_table(settings: Settings) -> None:
    from ingest.extractor import extract
    from ingest.parser import parse

    rows: list[tuple[str, str, str, str]] = []
    for spec in settings.docs:
        page = fetch(spec, settings, offline=True)
        doc = parse(page, spec)
        for fact in extract(doc, spec):
            if spec.is_scheme and fact.field not in {
                "expense_ratio",
                "exit_load",
                "min_sip",
                "min_lumpsum",
                "lock_in",
                "riskometer",
                "benchmark",
                "fund_manager",
                "investment_objective",
                "launch_date",
                "registrar_agent",
                "category",
                "aum",
            }:
                continue
            rows.append((spec.id, fact.field, fact.raw_text, fact.url.split("/")[-1]))

    if not rows:
        print("no facts extracted")
        return

    w_id = max(len(r[0]) for r in rows)
    w_f = max(len(r[1]) for r in rows)
    w_v = max(len(r[2]) for r in rows)
    print(f"{'doc':<{w_id}}  {'field':<{w_f}}  {'value':<{w_v}}  source")
    print("-" * (w_id + w_f + w_v + 20))
    for doc_id, field, value, src in rows:
        print(f"{doc_id:<{w_id}}  {field:<{w_f}}  {value:<{w_v}}  {src}")
    print(f"\n{len(rows)} facts across {len(settings.docs)} documents")


def main(argv: list[str] | None = None) -> int:
    from ingest.console import setup_stdout

    setup_stdout()
    parser = argparse.ArgumentParser(description="Load the allowlisted corpus")
    parser.add_argument("--offline", action="store_true", help="use cached snapshots")
    parser.add_argument("--verify", action="store_true", help="print extracted fact table")
    args = parser.parse_args(argv)

    settings = load_settings()
    if args.verify:
        _print_verify_table(settings)
        return 0

    for spec in settings.docs:
        page = fetch(spec, settings, offline=args.offline)
        detail = f"{len(page.html)} chars" if not spec.is_pdf else f"{len(page.pdf_bytes or b'')} bytes"
        print(f"{spec.id}: {page.status} {detail} sha256={page.sha256[:12]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
