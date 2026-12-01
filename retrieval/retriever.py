"""STAGE 4d — RETRIEVAL: facts-first lookup, vector fallback, fusion, MMR.

Produces an Evidence pack: the fact (if any), supporting chunks, one source URL,
its snapshot date, and a confidence score. No LLM is involved here.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from datetime import date
from typing import Any

from ingest.chunker import Chunk
from ingest.config import Settings, load_settings
from ingest.models import Fact
from retrieval import fusion, lexical
from retrieval.query_understanding import (
    AMC_FACT_FIELDS,
    SCHEME_FACT_FIELDS,
    Intent,
    Query,
    understand,
)

MMR_TOP_K = 4


@dataclass(frozen=True, slots=True)
class Evidence:
    kind: str  # "fact" | "prose" | "insufficient" | "refusal" | "clarify"
    fact: Fact | None
    chunks: tuple[Chunk, ...]
    source_url: str
    source_name: str
    snapshot_date: date | None
    confidence: float
    top_doc_ids: tuple[str, ...]
    reason: str = ""
    facts: tuple[Fact, ...] = ()


def _fact_from_row(row: dict[str, str]) -> Fact:
    return Fact(
        fact_id=row["fact_id"],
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


def load_facts_index() -> dict[tuple[str, str], Fact]:
    from ingest.config import FACTS_PATH

    data = json.loads(FACTS_PATH.read_text(encoding="utf-8"))
    return {
        (row["doc_id"], row["field"]): _fact_from_row(row)
        for row in data["facts"].values()
    }


def _chunk_from_meta(chunk_id: str, text: str, meta: dict[str, Any], settings: Settings) -> Chunk:
    doc_id = meta["doc_id"]
    spec = settings.doc(doc_id)
    section = meta.get("section", "")
    if spec.is_scheme:
        plan = " ".join(p for p in (spec.plan, spec.option) if p)
        header = f"{spec.scheme} ({plan}) · {section} · "
    else:
        header = f"{spec.name} · {section} · "
    return Chunk(
        id=chunk_id,
        doc_id=doc_id,
        text=text,
        header=header,
        chunk_type=meta.get("chunk_type", "prose"),  # type: ignore[arg-type]
        section=section,
        field=meta.get("field") or None,
        metadata={k: str(v) for k, v in meta.items()},
    )


def _vector_search(
    q: Query, settings: Settings
) -> tuple[dict[str, float], dict[str, list[float]], dict[str, Chunk]]:
    from ingest.embedder import get_collection

    collection = get_collection(settings)
    where = {"doc_id": q.scheme_id} if q.scheme_id else None
    result = collection.query(
        query_texts=[q.normalized],
        n_results=settings.top_k,
        where=where,
        include=["documents", "metadatas", "distances", "embeddings"],
    )

    ids = result.get("ids", [[]])[0]
    docs = result.get("documents", [[]])[0]
    metas = result.get("metadatas", [[]])[0]
    distances = result.get("distances", [[]])[0]
    embeddings = result.get("embeddings", [[]])[0]

    cosine: dict[str, float] = {}
    emb_map: dict[str, list[float]] = {}
    chunk_map: dict[str, Chunk] = {}
    for chunk_id, text, meta, distance, embedding in zip(ids, docs, metas, distances, embeddings):
        cosine[chunk_id] = max(0.0, 1.0 - float(distance))
        emb_map[chunk_id] = list(embedding)
        chunk_map[chunk_id] = _chunk_from_meta(chunk_id, text, meta, settings)
    return cosine, emb_map, chunk_map


def _insufficient(settings: Settings, reason: str) -> Evidence:
    amc = settings.doc("amc_hdfc")
    return Evidence(
        kind="insufficient",
        fact=None,
        chunks=(),
        source_url=amc.url,
        source_name=amc.name,
        snapshot_date=settings.snapshot,
        confidence=0.0,
        top_doc_ids=(),
        reason=reason,
    )


def retrieve(q: Query, settings: Settings) -> Evidence:
    if q.intent in {
        Intent.REFUSE_ADVICE,
        Intent.REFUSE_PERFORMANCE,
        Intent.REFUSE_PII,
        Intent.REFUSE_INJECTION,
        Intent.OUT_OF_CORPUS,
    }:
        return Evidence(
            kind="refusal",
            fact=None,
            chunks=(),
            source_url="",
            source_name="",
            snapshot_date=None,
            confidence=1.0,
            top_doc_ids=(),
            reason=q.intent.value,
        )

    if q.ambiguous:
        return Evidence(
            kind="clarify",
            fact=None,
            chunks=(),
            source_url="",
            source_name="",
            snapshot_date=None,
            confidence=0.0,
            top_doc_ids=(),
            reason="ambiguous_scheme",
        )

    # An unclear question has no field or scheme to ground retrieval. Returning
    # here avoids paying the embedding-model cost just to say "I don't know".
    if q.intent == Intent.UNCLEAR:
        return _insufficient(settings, "unclear_question")

    # Statement how-tos are not in the five pages (capability flag).
    if q.field == "statement_download" and not settings.capabilities.get(
        "statement_download", False
    ):
        return _insufficient(settings, "statement_not_in_corpus")

    facts = load_facts_index()

    # --- 1a. AMC facts (one page, no scheme needed) -------------------------
    if q.field in AMC_FACT_FIELDS:
        fact = facts.get(("amc_hdfc", q.field))
        if fact is not None:
            amc = settings.doc("amc_hdfc")
            return Evidence(
                kind="fact",
                fact=fact,
                chunks=(),
                source_url=fact.url,
                source_name=amc.name,
                snapshot_date=fact.snapshot_date,
                confidence=0.95,
                top_doc_ids=("amc_hdfc",),
            )

    # --- 1b. aggregate across every scheme page -----------------------------
    if q.aggregate and q.field in SCHEME_FACT_FIELDS:
        collected = tuple(
            fact
            for spec in settings.scheme_docs
            if (fact := facts.get((spec.id, q.field))) is not None and fact.value.strip()
        )
        if len(collected) >= 2:
            amc = settings.doc("amc_hdfc")
            return Evidence(
                kind="aggregate",
                fact=None,
                facts=collected,
                chunks=(),
                source_url=amc.url,
                source_name=amc.name,
                snapshot_date=settings.snapshot,
                confidence=0.95,
                top_doc_ids=tuple(f.doc_id for f in collected),
            )

    # --- 1c. structured how-to plane (official help article) ----------------
    if q.field == "statement_download" and settings.capabilities.get("statement_download"):
        for doc in settings.docs:
            if doc.page_type != "help":
                continue
            fact = facts.get((doc.id, q.field))
            if fact is not None:
                return Evidence(
                    kind="fact",
                    fact=fact,
                    chunks=(),
                    source_url=fact.url,
                    source_name=doc.name,
                    snapshot_date=fact.snapshot_date,
                    confidence=0.95,
                    top_doc_ids=(doc.id,),
                )

    # --- 1b. structured fact plane ------------------------------------------
    if q.field and q.scheme_id:
        fact = facts.get((q.scheme_id, q.field))
        if fact is not None:
            spec = settings.doc(q.scheme_id)
            return Evidence(
                kind="fact",
                fact=fact,
                chunks=(),
                source_url=fact.url,
                source_name=spec.name,
                snapshot_date=fact.snapshot_date,
                confidence=0.95,
                top_doc_ids=(q.scheme_id,),
            )

    # --- 2. vector plane ----------------------------------------------------
    cosine, emb_map, chunk_map = _vector_search(q, settings)
    if not cosine:
        return _insufficient(settings, "no_vector_hits")

    lex = lexical.search(q.normalized, settings)
    fused = fusion.fuse(cosine, lex)
    if not fused:
        return _insufficient(settings, "below_fusion_floor")

    ranked = fusion.mmr(
        list(fused.keys()),
        fused,
        emb_map,
        k=MMR_TOP_K,
        lam=settings.mmr_lambda,
    )
    chunks = tuple(chunk_map[c] for c in ranked)
    best = fused[ranked[0]] if ranked else 0.0

    if not chunks or best < settings.min_confidence:
        return _insufficient(settings, "low_confidence")

    top_doc_ids = tuple(dict.fromkeys(c.doc_id for c in chunks))
    spec = settings.doc(chunks[0].doc_id)
    return Evidence(
        kind="prose",
        fact=None,
        chunks=chunks,
        source_url=spec.url,
        source_name=spec.name,
        snapshot_date=chunks[0].metadata.get("snapshot_date") and date.fromisoformat(
            chunks[0].metadata["snapshot_date"]
        ),
        confidence=round(best, 4),
        top_doc_ids=top_doc_ids,
    )


def retrieve_for_text(
    text: str, context: str | None = None
) -> tuple[Query, Evidence, Settings]:
    q, settings = understand(text, context=context)
    return q, retrieve(q, settings), settings


def _as_json(q: Query, ev: Evidence) -> dict[str, Any]:
    return {
        "query": {
            "text": q.text,
            "normalized": q.normalized,
            "scheme_id": q.scheme_id,
            "scheme_method": q.scheme_method,
            "intent": q.intent.value,
            "field": q.field,
            "ambiguous": q.ambiguous,
            "aggregate": q.aggregate,
            "confidence": q.confidence,
        },
        "evidence": {
            "kind": ev.kind,
            "confidence": ev.confidence,
            "source_url": ev.source_url,
            "source_name": ev.source_name,
            "snapshot_date": ev.snapshot_date.isoformat() if ev.snapshot_date else None,
            "fact": ev.fact.as_dict() if ev.fact else None,
            "facts": [f.as_dict() for f in ev.facts],
            "top_doc_ids": list(ev.top_doc_ids),
            "chunks": [
                {"id": c.id, "doc_id": c.doc_id, "section": c.section, "text": c.text}
                for c in ev.chunks
            ],
            "reason": ev.reason,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Retrieve evidence for a question")
    parser.add_argument("question")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    q, ev, _ = retrieve_for_text(args.question)
    if args.json:
        print(json.dumps(_as_json(q, ev), indent=2, ensure_ascii=False))
    else:
        print(f"intent      : {q.intent.value}")
        print(f"scheme      : {q.scheme_id} ({q.scheme_method})")
        print(f"field       : {q.field}  ambiguous={q.ambiguous}")
        print(f"kind        : {ev.kind}  confidence={ev.confidence}")
        print(f"source      : {ev.source_name} — {ev.source_url}")
        if ev.fact:
            print(f"fact        : {ev.fact.raw_text}")
        for chunk in ev.chunks:
            print(f"chunk[{chunk.chunk_type}] {chunk.doc_id}/{chunk.section}: {chunk.text[:140]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
