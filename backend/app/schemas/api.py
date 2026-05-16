"""HTTP API schemas."""

from typing import Any

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    session_id: str | None = None
    message: str = Field(..., min_length=1, max_length=8000)


class ChatResponse(BaseModel):
    session_id: str
    facts: dict[str, Any]
    analysis: dict[str, Any]
    disclaimer: str
    latency_ms: int
    cache: dict[str, list[str]]


class PlanDebugResponse(BaseModel):
    plan: dict[str, Any]
