"""Discovery endpoints for the UI and smoke tests."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import APIRouter

from ingest.config import MANIFEST_PATH, load_settings
from ingest.embedder import check_staleness

router = APIRouter(tags=["meta"])

EXAMPLES: tuple[str, ...] = (
    "What is the expense ratio of HDFC ELSS Tax Saver Fund?",
    "What is the exit load on HDFC Flexi Cap Fund?",
    "How risky is HDFC Mid Cap Fund?",
)


@router.get("/examples")
def examples() -> dict[str, list[str]]:
    return {"examples": list(EXAMPLES)}


@router.get("/corpus")
def corpus() -> dict[str, object]:
    settings = load_settings()
    return {
        "snapshot": settings.snapshot.isoformat(),
        "documents": [
            {
                "id": doc.id,
                "name": doc.name,
                "url": doc.url,
                "page_type": doc.page_type,
            }
            for doc in settings.docs
        ],
    }


@router.get("/health")
def health() -> dict[str, object]:
    settings = load_settings()
    manifest: dict[str, object] = {}
    if MANIFEST_PATH.exists():
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    age = None
    if manifest.get("built_at"):
        built = datetime.fromisoformat(str(manifest["built_at"]))
        age = round((datetime.now(timezone.utc) - built).total_seconds() / 3600, 1)
    warning = check_staleness(settings)
    return {
        "status": "degraded" if warning else "ok",
        "warning": warning,
        "snapshot": settings.snapshot.isoformat(),
        "documents": len(settings.docs),
        "chunks": manifest.get("count", 0),
        "embedding_model": settings.embedding_model,
        "llm_model": settings.groq_model,
        "llm_configured": bool(settings.groq_api_key),
        "index_age_hours": age,
        "capabilities": settings.capabilities,
    }
