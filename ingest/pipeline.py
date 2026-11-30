"""Ingestion orchestrator: LOADING -> CHUNKING -> EMBEDDING.

Every stage is independently runnable, so each RAG phase can be demoed alone:

    python -m ingest.pipeline --stage load   --offline
    python -m ingest.pipeline --stage chunk
    python -m ingest.pipeline --stage embed
    python -m ingest.pipeline --stage all    --offline
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Literal

from ingest.config import (
    FACTS_PATH,
    NORMALIZED_DIR,
    Settings,
    load_settings,
)
from ingest.extractor import extract
from ingest.loader import fetch
from ingest.models import Document, Fact
from ingest.parser import parse

Stage = Literal["load", "chunk", "embed", "all"]


def _document_to_json(doc: Document) -> dict:
    return {
        "doc_id": doc.doc_id,
        "url": doc.url,
        "page_type": doc.page_type,
        "title": doc.title,
        "snapshot_date": doc.snapshot_date.isoformat(),
        "content_hash": doc.content_hash,
        "sections": [
            {
                "heading": s.heading,
                "order": s.order,
                "text": s.text,
            }
            for s in doc.sections
        ],
    }


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def run_load(settings: Settings, *, offline: bool) -> dict[str, Document]:
    NORMALIZED_DIR.mkdir(parents=True, exist_ok=True)
    documents: dict[str, Document] = {}
    facts: dict[str, Fact] = {}

    for spec in settings.docs:
        raw = fetch(spec, settings, offline=offline)
        doc = parse(raw, spec)
        doc_facts = extract(doc, spec)
        documents[doc.doc_id] = doc
        for fact in doc_facts:
            facts[fact.fact_id] = fact
        write_json(NORMALIZED_DIR / f"{doc.doc_id}.json", _document_to_json(doc))
        print(f"  {doc.doc_id:<16} sections={len(doc.sections):<3} facts={len(doc_facts)}")

    write_json(
        FACTS_PATH,
        {
            "snapshot": settings.snapshot.isoformat(),
            "facts": {fid: f.as_dict() for fid, f in sorted(facts.items())},
        },
    )
    print(f"  facts.json: {len(facts)} facts")
    return documents


def run(stage: Stage, *, offline: bool = False) -> None:
    settings = load_settings()

    if stage in ("load", "all"):
        print("[1/3] LOADING")
        run_load(settings, offline=offline)

    if stage in ("chunk", "all"):
        from ingest.chunker import build_all

        print("[2/3] CHUNKING")
        build_all(settings)

    if stage in ("embed", "all"):
        from ingest.embedder import build_index

        print("[3/3] EMBEDDING")
        build_index(settings)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the corpus index")
    parser.add_argument(
        "--stage",
        choices=("load", "chunk", "embed", "all"),
        default="all",
    )
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args(argv)
    run(args.stage, offline=args.offline)
    return 0


if __name__ == "__main__":
    sys.exit(main())
