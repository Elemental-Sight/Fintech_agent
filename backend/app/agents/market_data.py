"""Market Data Agent — OHLCV + deterministic indicators."""

from __future__ import annotations

import json
import logging
from typing import Any

import pandas as pd
from redis.asyncio import Redis

from app.adapters.yahoo import fetch_meta_yahoo, fetch_ohlcv_yahoo, to_yahoo_symbol
from app.cache.keys import indicator_key, meta_key, ohlcv_key
from app.core.config import get_settings
from app.indicators.compute import compute_indicators, ohlcv_compact_stats, spec_hash
from app.schemas.plan import IntentPlan
from app.utils.dates import resolve_yahoo_range

logger = logging.getLogger(__name__)


async def run_market_data(
    plan: IntentPlan,
    redis: Redis | None,
) -> dict[str, Any]:
    settings = get_settings()
    tickers = plan.tickers or ["VCB"]
    primary = tickers[0]
    ysym = to_yahoo_symbol(primary)
    start, end = resolve_yahoo_range(plan.date_spec)

    cache_hits: list[str] = []
    cache_misses: list[str] = []

    ohlcv_cache_k = ohlcv_key("yahoo", ysym, start, end)
    df: pd.DataFrame | None = None
    if redis:
        raw = await redis.get(ohlcv_cache_k)
        if raw:
            cache_hits.append(ohlcv_cache_k)
            df = pd.read_json(raw, orient="split")
            df.index = pd.to_datetime(df.index)

    if df is None:
        cache_misses.append(ohlcv_cache_k)
        df = await fetch_ohlcv_yahoo(ysym, start, end)
        if redis is not None and not df.empty:
            await redis.set(
                ohlcv_cache_k,
                df.to_json(orient="split", date_format="iso"),
                ex=settings.cache_ttl_ohlcv_seconds,
            )

    if df.empty:
        return {
            "ticker": primary,
            "yahoo_symbol": ysym,
            "date_range": {"start": start, "end": end},
            "error": "no_ohlcv",
            "company_meta": await fetch_meta_yahoo(ysym),
            "ohlcv_stats": {},
            "indicators": {},
            "cache_hits": cache_hits,
            "cache_misses": cache_misses,
            "provenance": "yahoo_finance",
        }

    meta_k = meta_key(ysym)
    meta: dict[str, Any]
    if redis:
        mraw = await redis.get(meta_k)
        if mraw:
            cache_hits.append(meta_k)
            meta = json.loads(mraw)
        else:
            cache_misses.append(meta_k)
            meta = await fetch_meta_yahoo(ysym)
            await redis.set(meta_k, json.dumps(meta), ex=settings.cache_ttl_meta_seconds)
    else:
        meta = await fetch_meta_yahoo(ysym)

    ind_hash = spec_hash(plan.indicators)
    ind_k = indicator_key(ysym, ind_hash)
    indicators_payload: dict[str, Any]
    if redis:
        iraw = await redis.get(ind_k)
        if iraw:
            cache_hits.append(ind_k)
            indicators_payload = json.loads(iraw)
        else:
            cache_misses.append(ind_k)
            indicators_payload = compute_indicators(df, plan.indicators)
            await redis.set(
                ind_k,
                json.dumps(indicators_payload, default=str),
                ex=settings.cache_ttl_indicator_seconds,
            )
    else:
        indicators_payload = compute_indicators(df, plan.indicators)

    return {
        "ticker": primary,
        "yahoo_symbol": ysym,
        "date_range": {"start": start, "end": end},
        "company_meta": meta,
        "ohlcv_stats": ohlcv_compact_stats(df),
        "indicators": indicators_payload,
        "cache_hits": cache_hits,
        "cache_misses": cache_misses,
        "provenance": "yahoo_finance",
    }
