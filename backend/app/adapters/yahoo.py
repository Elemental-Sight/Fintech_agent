"""Yahoo Finance adapter for VN-listed equities (suffix .VN)."""

# MVP_NOTE: Yahoo is unofficial delayed data — swap adapter for licensed venues later.

from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from typing import Any

import pandas as pd
import yfinance as yf

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


def to_yahoo_symbol(ticker: str) -> str:
    """Normalize local ticker (e.g. VCB) to Yahoo symbol (VCB.VN)."""
    t = ticker.strip().upper()
    if t.endswith(".VN"):
        return t
    return f"{t}.VN"


async def fetch_ohlcv_yahoo(symbol: str, start: str, end: str, settings: Settings | None = None) -> pd.DataFrame:
    """Fetch daily OHLCV via yfinance in a worker thread."""
    settings = settings or get_settings()

    def _sync() -> pd.DataFrame:
        t = yf.Ticker(symbol)
        df = t.history(start=start, end=end, auto_adjust=False)
        if df.empty:
            return df
        df = df.rename(
            columns={
                "Open": "open",
                "High": "high",
                "Low": "low",
                "Close": "close",
                "Volume": "volume",
            }
        )
        return df[["open", "high", "low", "close", "volume"]]

    last_exc: Exception | None = None
    for attempt in range(settings.yahoo_max_retries):
        try:
            df = await asyncio.to_thread(_sync)
            return df
        except Exception as e:
            last_exc = e
            logger.warning("yahoo fetch attempt %s failed: %s", attempt + 1, e)
            await asyncio.sleep(0.3 * (attempt + 1))
    if last_exc:
        raise last_exc
    return pd.DataFrame()


async def fetch_meta_yahoo(symbol: str) -> dict[str, Any]:
    """Best-effort company metadata from Yahoo (sector, industry, long name)."""

    def _sync() -> dict[str, Any]:
        t = yf.Ticker(symbol)
        info = getattr(t, "fast_info", None)
        name = None
        if info is not None:
            name = getattr(info, "name", None) or getattr(info, "currency", None)
        full = {}
        try:
            full = t.info or {}
        except Exception:
            pass
        return {
            "yahoo_symbol": symbol,
            "short_name": full.get("shortName") or full.get("longName") or name,
            "long_name": full.get("longName"),
            "sector": full.get("sector"),
            "industry": full.get("industry"),
            "exchange": full.get("exchange"),
            "currency": full.get("currency", "VND"),
        }

    return await asyncio.to_thread(_sync)


async def probe_symbol_exists(symbol: str) -> bool:
    """Lightweight check: non-empty history for last 5 days."""

    def _sync() -> bool:
        t = yf.Ticker(symbol)
        df = t.history(period="5d")
        return not df.empty

    return await asyncio.to_thread(_sync)
