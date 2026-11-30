"""FastAPI application entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api.routes import chat, health
from ingest.config import load_settings

settings = load_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ARG001
    from ingest.embedder import check_staleness

    warning = check_staleness(settings)
    if warning:
        print(f"WARNING: {warning}")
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
