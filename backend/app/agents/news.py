"""News Agent — RSS retrieval + sentiment (LLM when configured)."""

from __future__ import annotations

import json
import logging
from typing import Any

from redis.asyncio import Redis

from app.adapters.rss import aggregate_rss, configured_feed_urls, filter_by_ticker_or_sector
from app.cache.keys import hash_text, news_digest_key, sentiment_key
from app.core.config import get_settings
from app.core.llm import LLMError, chat_completion_json

logger = logging.getLogger(__name__)


async def _sentiment_batch(
    snippets: list[dict[str, Any]],
    label: str,
    redis: Redis | None,
) -> dict[str, Any]:
    settings = get_settings()
    text_blob = "\n".join(
        f"[{i}] {s.get('title','')}: {s.get('summary','')[:240]}"
        for i, s in enumerate(snippets[:15])
    )
    if not text_blob.strip():
        return {"label": "neutral", "confidence": 0.0, "reason": "no_snippets"}

    h = hash_text(text_blob)
    sk = sentiment_key(h)
    if redis:
        cached = await redis.get(sk)
        if cached:
            return json.loads(cached)

    if not settings.xai_api_key:
        return {
            "label": "neutral",
            "confidence": 0.2,
            "reason": "LLM unavailable; configure XAI_API_KEY for sentiment.",
        }

    try:
        result = await chat_completion_json(
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You classify Vietnamese equity news sentiment. "
                        'Return JSON {"label":"positive"|"neutral"|"negative",'
                        '"confidence":0-1,"reason":"one sentence"} only.'
                    ),
                },
                {
                    "role": "user",
                    "content": f"Scope: {label}\nSnippets:\n{text_blob[:3500]}",
                },
            ],
            model=settings.xai_sentiment_model,
            temperature=0,
            max_tokens=200,
        )
        if redis:
            await redis.set(sk, json.dumps(result), ex=86400)
        return result
    except LLMError as e:
        logger.warning("sentiment LLM failed: %s", e)
        return {"label": "neutral", "confidence": 0.0, "reason": str(e)}


async def run_news(
    plan,
    redis: Redis | None,
) -> dict[str, Any]:
    settings = get_settings()
    feeds = configured_feed_urls()
    entries = await aggregate_rss(feeds)

    primary = plan.tickers[0] if plan.tickers else None
    filtered = filter_by_ticker_or_sector(entries, primary, plan.sector_hint)
    if not filtered:
        filtered = entries[:15]

    bucket = "sector" if plan.sector_hint else (primary or "market")
    nk = news_digest_key(bucket, hash_text(json.dumps([e.get("link") for e in filtered[:20]])))
    if redis:
        cached = await redis.get(nk)
        if cached:
            return json.loads(cached)

    scope_label = (
        f"sector:{plan.sector_hint}"
        if plan.sector_hint
        else (f"ticker:{primary}" if primary else "market")
    )
    sentiment = await _sentiment_batch(filtered, scope_label, redis)

    # Market-wide sentiment (reuse snippets when sector/ticker specific)
    market_sent = await _sentiment_batch(entries[:15], "market:VN equities", redis)

    payload = {
        "scope": scope_label,
        "articles_sample": [
            {"title": e.get("title"), "link": e.get("link"), "published": e.get("published")}
            for e in filtered[:10]
        ],
        "sentiment": sentiment,
        "market_sentiment": market_sent,
    }
    if redis:
        await redis.set(nk, json.dumps(payload, default=str), ex=settings.cache_ttl_news_seconds)
    return payload
