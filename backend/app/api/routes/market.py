"""Direct market data endpoints (debug / integrations)."""

from datetime import date

import pandas as pd
from fastapi import APIRouter, Depends, Query, Request
from redis.asyncio import Redis

from app.adapters.yahoo import fetch_ohlcv_yahoo, fetch_meta_yahoo, to_yahoo_symbol
from app.cache.keys import ohlcv_key
from app.core.config import get_settings
from app.indicators.compute import compute_indicators, ohlcv_compact_stats, spec_hash
from app.schemas.plan import DateMode, DateSpec, IndicatorKind, IndicatorSpec, IntentPlan
from app.utils.dates import resolve_yahoo_range

router = APIRouter(prefix="/v1/market", tags=["market"])


def _redis(request: Request) -> Redis | None:
    return getattr(request.app.state, "redis", None)


@router.get("/{ticker}/ohlcv")
async def get_ohlcv(
    ticker: str,
    request: Request,
    last_days: int | None = Query(default=None, ge=1, le=3650),
    last_months: int | None = Query(default=None, ge=1, le=120),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    sample: int = Query(default=60, ge=5, le=500),
) -> dict:
    """Return compact OHLCV stats plus a bounded tail sample (not full history dump)."""
    if date_from and date_to:
        spec = DateSpec(mode=DateMode.RANGE, start=date_from, end=date_to)
    elif last_days:
        spec = DateSpec(mode=DateMode.LAST_DAYS, n_days=last_days)
    elif last_months:
        spec = DateSpec(mode=DateMode.LAST_MONTHS, n_months=last_months)
    else:
        spec = DateSpec(mode=DateMode.LAST_MONTHS, n_months=3)

    ysym = to_yahoo_symbol(ticker)
    start, end = resolve_yahoo_range(spec)
    redis = _redis(request)
    settings = get_settings()
    cache_k = ohlcv_key("yahoo", ysym, start, end)

    df: pd.DataFrame | None = None
    if redis:
        raw = await redis.get(cache_k)
        if raw:
            df = pd.read_json(raw, orient="split")
            df.index = pd.to_datetime(df.index)

    if df is None:
        df = await fetch_ohlcv_yahoo(ysym, start, end)
        if redis is not None and not df.empty:
            await redis.set(
                cache_k,
                df.to_json(orient="split", date_format="iso"),
                ex=settings.cache_ttl_ohlcv_seconds,
            )

    if df.empty:
        return {"ticker": ticker.upper(), "yahoo_symbol": ysym, "error": "no_data"}

    tail = df.tail(sample).reset_index()
    first_col = tail.columns[0]
    tail = tail.rename(columns={first_col: "date"})
    tail["date"] = pd.to_datetime(tail["date"]).dt.strftime("%Y-%m-%d")
    rows = tail.to_dict(orient="records")
    return {
        "ticker": ticker.upper(),
        "yahoo_symbol": ysym,
        "stats": ohlcv_compact_stats(df),
        "sample_rows": rows,
    }


@router.get("/{ticker}/indicators")
async def get_indicators(
    ticker: str,
    request: Request,
    last_months: int = Query(default=3, ge=1, le=120),
    sma: list[int] | None = Query(default=None),
    ema: list[int] | None = Query(default=None),
    rsi: list[int] | None = Query(default=None),
    macd: bool = Query(default=False),
) -> dict:
    specs: list[IndicatorSpec] = []
    for w in sma or []:
        specs.append(IndicatorSpec(kind=IndicatorKind.SMA, window=w))
    for w in ema or []:
        specs.append(IndicatorSpec(kind=IndicatorKind.EMA, window=w))
    for w in rsi or []:
        specs.append(IndicatorSpec(kind=IndicatorKind.RSI, window=w))
    if macd:
        specs.append(IndicatorSpec(kind=IndicatorKind.MACD))
    if not specs:
        specs = [
            IndicatorSpec(kind=IndicatorKind.SMA, window=20),
            IndicatorSpec(kind=IndicatorKind.RSI, window=14),
        ]

    plan = IntentPlan(
        raw_message="api",
        tickers=[ticker.upper()],
        date_spec=DateSpec(mode=DateMode.LAST_MONTHS, n_months=last_months),
        indicators=specs,
        needs_news=False,
        needs_reports=False,
    )

    from app.agents.market_data import run_market_data

    redis = _redis(request)
    payload = await run_market_data(plan, redis)
    payload.pop("cache_hits", None)
    payload.pop("cache_misses", None)
    return payload
