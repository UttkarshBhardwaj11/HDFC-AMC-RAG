"""FastAPI application entrypoint."""

from __future__ import annotations

import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api.routes import chat, health
from ingest.config import load_settings

settings = load_settings()


def _warm_embeddings() -> None:
    """Load the embedding model off the request path so the first query is fast."""
    try:
        from ingest.embedder import warm_query_model

        warm_query_model(settings)
    except Exception as exc:  # noqa: BLE001 - warmup must never block startup
        print(f"WARNING: could not warm embedding model: {exc}")


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ARG001
    from ingest.embedder import check_staleness

    warning = check_staleness(settings)
    if warning:
        print(f"WARNING: {warning}")
    threading.Thread(target=_warm_embeddings, daemon=True).start()
    yield


app = FastAPI(
    title="Mutual Fund FAQ",
    version="1.0.0",
    description="Facts-only assistant for the allowlisted Groww pages.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.allowed_origins),
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)

app.include_router(chat.router, prefix="/api")
app.include_router(health.router, prefix="/api")


@app.exception_handler(Exception)
async def error_envelope(request: Request, exc: Exception) -> JSONResponse:  # noqa: ARG001
    return JSONResponse(
        status_code=500,
        content={"error": "internal_error", "message": "Please try again."},
    )
