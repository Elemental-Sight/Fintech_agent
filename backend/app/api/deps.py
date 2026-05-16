"""FastAPI dependencies."""

from typing import Annotated

from fastapi import Depends
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.requests import Request

from app.db.session import get_db_session


async def get_redis(request: Request) -> Redis | None:
    return getattr(request.app.state, "redis", None)


DbSession = Annotated[AsyncSession, Depends(get_db_session)]
RedisOpt = Annotated[Redis | None, Depends(get_redis)]
