"""STAGE 2 — CHUNKING: facts -> fact cards, prose -> semantic chunks.

Deterministic by construction: identical inputs produce identical chunk ids,
identical JSONL bytes, and identical embeddings.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from ingest.config import CHUNKS_DIR, FACTS_PATH, NORMALIZED_DIR, DocSpec, Settings, load_settings
from ingest.models import Document, Fact, Section

ChunkType = Literal["fact_card", "prose", "howto", "amc"]

TARGET_CHARS = 600
MAX_CHARS = 880  # ~220 tokens
MIN_CHARS = 60
OVERLAP_RATIO = 0.15

HOWTO_RE = re.compile(
    r"how to|download|statement|steps|process|invest in|apply|redeem", re.IGNORECASE
)
SENTENCE_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9₹\"'(])")


@dataclass(frozen=True, slots=True)
class Chunk:
    id: str
    doc_id: str
    text: str
    header: str
    chunk_type: ChunkType
    section: str
    field: str | None
    metadata: dict[str, str] = field(default_factory=dict)

    def embed_text(self) -> str:
        return f"{self.header}{self.text}"

    def as_json(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "doc_id": self.doc_id,
            "text": self.text,
            "header": self.header,
            "chunk_type": self.chunk_type,
            "section": self.section,
            "field": self.field,
            "metadata": self.metadata,
        }


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def chunk_id(doc_id: str, section: str, index: int, text: str) -> str:
    return hashlib.sha256(f"{doc_id}|{section}|{index}|{text}".encode("utf-8")).hexdigest()[:16]


def _split_sentences(text: str) -> list[str]:
    parts = [p.strip() for p in SENTENCE_RE.split(text) if p.strip()]
    return parts or [text]


def _hard_split(sentence: str, limit: int) -> list[str]:
    words = sentence.split()
    out: list[str] = []
    buf: list[str] = []
    for word in words:
        if sum(len(w) + 1 for w in buf) + len(word) > limit and buf:
            out.append(" ".join(buf))
            buf = []
        buf.append(word)
    if buf:
        out.append(" ".join(buf))
    return out


def split_prose(text: str, *, target: int = TARGET_CHARS, maximum: int = MAX_CHARS) -> list[str]:
    """Pack sentences into ~target-char chunks with 15% sentence overlap."""
    sentences: list[str] = []
    for sentence in _split_sentences(text):
        if len(sentence) > maximum:
            sentences.extend(_hard_split(sentence, maximum))
        else:
            sentences.append(sentence)

    chunks: list[str] = []
    current: list[str] = []
    size = 0

    for sentence in sentences:
        if size + len(sentence) + 1 > target and current:
            chunks.append(" ".join(current))
            overlap: list[str] = []
            overlap_len = 0
            for prev in reversed(current):
                if overlap_len + len(prev) > target * OVERLAP_RATIO:
                    break
                overlap.insert(0, prev)
                overlap_len += len(prev) + 1
            current = overlap
            size = sum(len(s) + 1 for s in current)
        current.append(sentence)
        size += len(sentence) + 1

    if current:
        chunks.append(" ".join(current))
    return [c for c in chunks if len(c) >= MIN_CHARS] or [text[:maximum]]


def header_for(spec: DocSpec, section: str) -> str:
    plan = " ".join(p for p in (spec.plan, spec.option) if p)
    if spec.scheme:
        if plan:
            return f"{spec.scheme} ({plan}) · {section} · "
        return f"{spec.scheme} · {section} · "
    return f"{spec.name} · {section} · "


def _header(spec: DocSpec, section: str) -> str:
    return header_for(spec, section)


def _metadata(
    doc: Document, spec: DocSpec, section: str, field_name: str | None, chunk_type: str
) -> dict[str, str]:
    return {
        "doc_id": doc.doc_id,
        "url": doc.url,
        "page_type": doc.page_type,
        "source_type": spec.source_type,
        "source_kind": spec.doc_kind or "",
        "scheme": spec.scheme or "",
        "scheme_id": spec.effective_scheme_id,
        "plan": spec.plan or "",
        "option": spec.option or "",
        "category": spec.category or "",
        "section": section,
        "field": field_name or "",
        "chunk_type": chunk_type,
        "snapshot_date": doc.snapshot_date.isoformat(),
        "content_hash": doc.content_hash,
    }


def chunk_document(doc: Document, spec: DocSpec, facts: list[Fact]) -> list[Chunk]:
    chunks: list[Chunk] = []

    # --- structured plane: one atomic fact card per fact -------------------
    for fact in sorted(facts, key=lambda f: f.field):
        section = fact.section
        text = fact.raw_text
        chunks.append(
            Chunk(
                id=chunk_id(doc.doc_id, f"fact:{fact.field}", 0, text),
                doc_id=doc.doc_id,
                text=text,
                header=_header(spec, section),
                chunk_type="fact_card",
                section=section,
                field=fact.field,
                metadata=_metadata(doc, spec, section, fact.field, "fact_card"),
            )
        )

    # --- unstructured plane: prose / how-to --------------------------------
    for section in doc.sections:
        text = _clean(section.text)
        if len(text) < MIN_CHARS:
            continue
        if HOWTO_RE.search(section.heading):
            chunk_type: ChunkType = "howto"
            pieces = [text[:MAX_CHARS]]
        elif spec.page_type == "amc_overview":
            chunk_type = "amc"
            pieces = split_prose(text)
        else:
            chunk_type = "prose"
            pieces = split_prose(text)

        for index, piece in enumerate(pieces):
            chunks.append(
                Chunk(
                    id=chunk_id(doc.doc_id, section.heading, index, piece),
                    doc_id=doc.doc_id,
                    text=piece,
                    header=_header(spec, section.heading),
                    chunk_type=chunk_type,
                    section=section.heading,
                    field=None,
                    metadata=_metadata(doc, spec, section.heading, None, chunk_type),
                )
            )

    return chunks


def load_facts() -> dict[str, dict[str, str]]:
    data = json.loads(FACTS_PATH.read_text(encoding="utf-8"))
    return data["facts"]


def load_document(doc_id: str) -> Document:
    raw = json.loads((NORMALIZED_DIR / f"{doc_id}.json").read_text(encoding="utf-8"))
    sections = tuple(
        Section(heading=s["heading"], order=s["order"], text=s["text"])
        for s in raw["sections"]
    )
    from datetime import date

    return Document(
        doc_id=raw["doc_id"],
        url=raw["url"],
        page_type=raw["page_type"],
        title=raw["title"],
        snapshot_date=date.fromisoformat(raw["snapshot_date"]),
        sections=sections,
        raw_html_path="",
        content_hash=raw["content_hash"],
    )


def _fact_objects(doc_id: str) -> list[Fact]:
    from datetime import date

    facts = []
    for fid, row in load_facts().items():
        if row["doc_id"] != doc_id:
            continue
        facts.append(
            Fact(
                fact_id=fid,
                doc_id=row["doc_id"],
                scheme=row["scheme"] or None,
                plan=row["plan"] or None,
                option=row["option"] or None,
                category=row["category"] or None,
                field=row["field"],
                value=row["value"],
                unit=row["unit"],
                raw_text=row["raw_text"],
                section=row["section"],
                url=row["url"],
                snapshot_date=date.fromisoformat(row["snapshot_date"]),
            )
        )
    return facts


def build_all(settings: Settings) -> dict[str, list[Chunk]]:
    CHUNKS_DIR.mkdir(parents=True, exist_ok=True)
    all_chunks: dict[str, list[Chunk]] = {}

    for spec in settings.docs:
        doc = load_document(spec.id)
        chunks = chunk_document(doc, spec, _fact_objects(spec.id))
        all_chunks[spec.id] = chunks
        path = CHUNKS_DIR / f"{spec.id}.jsonl"
        with path.open("w", encoding="utf-8", newline="\n") as fh:
            for chunk in chunks:
                fh.write(json.dumps(chunk.as_json(), sort_keys=True, ensure_ascii=False) + "\n")
        print(f"  {spec.id:<16} {len(chunks):>3} chunks -> {path.name}")

    total = sum(len(c) for c in all_chunks.values())
    print(f"  total: {total} chunks")
    return all_chunks


def stats(settings: Settings) -> None:
    all_chunks = build_all(settings)
    print()
    print(f"{'doc':<16} {'total':>5} {'fact':>5} {'prose':>6} {'howto':>6} {'amc':>4} {'min':>5} {'max':>5} {'mean':>6}")
    print("-" * 68)
    for doc_id, chunks in all_chunks.items():
        counts = Counter(c.chunk_type for c in chunks)
        sizes = [len(c.text) for c in chunks] or [0]
        print(
            f"{doc_id:<16} {len(chunks):>5} {counts['fact_card']:>5} {counts['prose']:>6} "
            f"{counts['howto']:>6} {counts['amc']:>4} {min(sizes):>5} {max(sizes):>5} "
            f"{sum(sizes)/len(sizes):>6.0f}"
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Chunk normalized documents")
    parser.add_argument("--stats", action="store_true")
    args = parser.parse_args(argv)
    settings = load_settings()
    if args.stats:
        stats(settings)
    else:
        build_all(settings)
    return 0


if __name__ == "__main__":
    sys.exit(main())
