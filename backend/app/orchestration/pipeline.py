"""End-to-end orchestration — retrieval-first, conditional LLM stages."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any
from uuid import UUID

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.advisory import run_advisory
from app.agents.market_data import run_market_data
from app.agents.news import run_news
from app.agents.reports import run_reports
from app.agents.router import build_intent_plan
from app.memory.session import append_message

logger = logging.getLogger(__name__)


async def run_chat_turn(
    *,
    message: str,
    session_id: UUID | None,
    redis: Redis | None,
    db: AsyncSession | None,
) -> tuple[dict[str, Any], dict[str, list[str]], int]:
    """
    Execute router → parallel retrieval agents → advisory synthesis.
    Returns (response_body, cache_summary, latency_ms).
    """
    t0 = time.perf_counter()
    plan = await build_intent_plan(message)

    keys: list[str] = []
    coros: list[Any] = []
    if plan.needs_market:
        keys.append("market")
        coros.append(run_market_data(plan, redis))
    if plan.needs_news:
        keys.append("news")
        coros.append(run_news(plan, redis))

    # PERFORMANCE_NOTE: IO-bound providers run concurrently when both requested.
    zipped: dict[str, Any] = {}
    if coros:
        results = await asyncio.gather(*coros)
        zipped = dict(zip(keys, results, strict=True))

    market = zipped.get("market") if plan.needs_market else None
    news = zipped.get("news") if plan.needs_news else {"skipped": True}

    primary = plan.tickers[0] if plan.tickers else "VCB"
    reports = await run_reports(primary) if plan.needs_reports else {"skipped": True}

    advisory_payload = {
        "plan": plan.model_dump(mode="json"),
        "market": market,
        "news": news,
        "reports": reports,
    }
    advisory = await run_advisory(advisory_payload) if plan.needs_advisory else {}

    hits: list[str] = []
    misses: list[str] = []
    if market:
        hits.extend(market.pop("cache_hits", []))
        misses.extend(market.pop("cache_misses", []))

    latency_ms = int((time.perf_counter() - t0) * 1000)

    facts = {
        "intent_plan": plan.model_dump(mode="json"),
        "market": market,
        "news": news if plan.needs_news else {"skipped": True},
        "reports": reports if plan.needs_reports else {"skipped": True},
    }
    analysis = {"advisory": advisory}

    if db is not None and session_id is not None:
        await append_message(db, session_id, "user", message)
        preview = str(analysis)[:2000]
        await append_message(db, session_id, "assistant", preview)

    return (
        {"facts": facts, "analysis": analysis},
        {"hits": hits, "misses": misses},
        latency_ms,
    )
