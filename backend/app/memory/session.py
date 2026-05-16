"""Short-term session persistence — Postgres-backed."""

from __future__ import annotations

import hashlib
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.session_models import ChatMessage, ChatSession


def _hash_content(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


async def ensure_session(db: AsyncSession, session_id: UUID | None) -> UUID:
    """Create or reuse a chat session row."""
    if session_id:
        res = await db.execute(select(ChatSession).where(ChatSession.id == session_id))
        if res.scalar_one_or_none():
            return session_id
    sid = uuid4()
    db.add(ChatSession(id=sid))
    await db.commit()
    return sid


async def append_message(db: AsyncSession, session_id: UUID, role: str, content: str) -> None:
    preview = content[:4000]
    msg = ChatMessage(
        session_id=session_id,
        role=role,
        content_hash=_hash_content(content),
        content_preview=preview,
    )
    db.add(msg)
    await db.commit()
