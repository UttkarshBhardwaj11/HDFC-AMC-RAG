"""STAGE 4b — lexical search (BM25) over the chunk set.

Tiny corpus (~100-200 chunks), so an in-memory index rebuilt on first use is
enough. Rescues exact tokens the embedding model blurs: "0.68", "NIFTY 500",
"capital gains".
"""

from __future__ import annotations

import math
import re
from collections import Counter

from ingest.chunker import Chunk
from ingest.config import Settings

TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9.]*")

K1 = 1.5
B = 0.75

_index: dict[str, object] | None = None


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower())


class BM25:
    def __init__(self, chunks: list[Chunk]) -> None:
        self.chunk_ids = [c.id for c in chunks]
        self.docs = [tokenize(f"{c.header} {c.text}") for c in chunks]
        self.doc_len = [len(d) for d in self.docs]
        self.avg_len = (sum(self.doc_len) / len(self.doc_len)) if self.docs else 0.0
        self.tf = [Counter(d) for d in self.docs]
        df: Counter[str] = Counter()
        for tokens in self.docs:
            df.update(set(tokens))
        n = len(self.docs)
        self.idf = {
            term: math.log(1 + (n - freq + 0.5) / (freq + 0.5)) for term, freq in df.items()
        }

    def search(self, query: str, limit: int = 20) -> dict[str, float]:
        terms = tokenize(query)
        scores: dict[str, float] = {}
        for idx, chunk_id in enumerate(self.chunk_ids):
            tf = self.tf[idx]
            length = self.doc_len[idx] or 1
            score = 0.0
            for term in terms:
                freq = tf.get(term, 0)
                if not freq:
                    continue
                idf = self.idf.get(term, 0.0)
                denom = freq + K1 * (1 - B + B * length / (self.avg_len or 1))
                score += idf * (freq * (K1 + 1)) / denom
            if score > 0:
                scores[chunk_id] = score
        return dict(sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:limit])


def get_index(settings: Settings) -> BM25:
    global _index
    if _index is None:
        from ingest.embedder import load_chunks

        _index = {"bm25": BM25(load_chunks()), "settings": settings}
    return _index["bm25"]  # type: ignore[return-value]


def reset() -> None:
    global _index
    _index = None


def search(query: str, settings: Settings, limit: int = 20) -> dict[str, float]:
    return get_index(settings).search(query, limit=limit)
