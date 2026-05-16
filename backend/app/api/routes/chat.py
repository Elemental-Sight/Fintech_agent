"""Primary conversational endpoint."""

from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import get_db_session
from app.memory.session import ensure_session
from app.orchestration.pipeline import run_chat_turn
from app.schemas.api import ChatRequest, ChatResponse

router = APIRouter(prefix="/v1", tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
async def chat(
    body: ChatRequest,
    request: Request,
    db: AsyncSession = Depends(get_db_session),
) -> ChatResponse:
    settings = get_settings()
    redis = getattr(request.app.state, "redis", None)

    sid_in: UUID | None = None
    if body.session_id:
        try:
            sid_in = UUID(body.session_id)
        except ValueError:
            sid_in = None

    sid = await ensure_session(db, sid_in)
    inner, cache, latency_ms = await run_chat_turn(
        message=body.message,
        session_id=sid,
        redis=redis,
        db=db,
    )
    return ChatResponse(
        session_id=str(sid),
        facts=inner["facts"],
        analysis=inner["analysis"],
        disclaimer=settings.advisory_disclaimer,
        latency_ms=latency_ms,
        cache=cache,
    )
