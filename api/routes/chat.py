"""POST /api/chat — streamed chat responses."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from api.rate_limit import limiter

from api.pipeline import iter_chat
from api.sse import frame

router = APIRouter(tags=["chat"])


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=500)
    session_id: str | None = Field(default=None, max_length=64)


@router.post("/chat")
def chat(request: ChatRequest, http_request: Request) -> StreamingResponse:
    key = http_request.client.host if http_request.client else "unknown"
    if not limiter.check(key):
        raise HTTPException(status_code=429, detail="Too many requests. Try again shortly.")

    def events():
        for event, data in iter_chat(request.message, request.session_id):
            yield frame(event, data)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )
