"""STAGE 4c — score fusion and MMR diversification."""

from __future__ import annotations

import math

ALPHA = 0.7
FLOOR = 0.30


def normalize_lexical(scores: dict[str, float]) -> dict[str, float]:
    if not scores:
        return {}
    top = max(scores.values()) or 1.0
    return {k: v / top for k, v in scores.items()}


def fuse(cosine: dict[str, float], lexical: dict[str, float], alpha: float = ALPHA) -> dict[str, float]:
    """0.7 * cosine + 0.3 * normalised BM25, dropping weak candidates."""
    lex = normalize_lexical(lexical)
    fused: dict[str, float] = {}
    for chunk_id, cos in cosine.items():
        score = alpha * cos + (1 - alpha) * lex.get(chunk_id, 0.0)
        if score >= FLOOR:
            fused[chunk_id] = score
    return dict(sorted(fused.items(), key=lambda kv: kv[1], reverse=True))


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def mmr(
    candidates: list[str],
    relevance: dict[str, float],
    embeddings: dict[str, list[float]],
    k: int = 4,
    lam: float = 0.7,
) -> list[str]:
    """Maximal marginal relevance: relevance minus redundancy."""
    selected: list[str] = []
    pool = [c for c in candidates if c in embeddings]
    while pool and len(selected) < k:
        best_id, best_score = None, -1e9
        for candidate in pool:
            redundancy = 0.0
            if selected:
                redundancy = max(
                    _cosine(embeddings[candidate], embeddings[s]) for s in selected
                )
            score = lam * relevance.get(candidate, 0.0) - (1 - lam) * redundancy
            if score > best_score:
                best_id, best_score = candidate, score
        if best_id is None:
            break
        selected.append(best_id)
        pool.remove(best_id)
    return selected
