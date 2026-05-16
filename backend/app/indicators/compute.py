"""Technical indicators — deterministic only (no LLM). Pure pandas (no pandas-ta dependency)."""

from __future__ import annotations

import hashlib
import json
from typing import Any

import pandas as pd

from app.schemas.plan import IndicatorKind, IndicatorSpec


def _sma(series: pd.Series, length: int) -> pd.Series:
    return series.rolling(window=length, min_periods=length).mean()


def _ema(series: pd.Series, length: int) -> pd.Series:
    return series.ewm(span=length, adjust=False).mean()


def _rsi(series: pd.Series, length: int) -> pd.Series:
    """Classic RSI (simple rolling avg gains/losses) — adequate for MVP visualization signals."""
    delta = series.diff()
    gains = delta.clip(lower=0.0)
    losses = (-delta.clip(upper=0.0))
    avg_gain = gains.rolling(length, min_periods=length).mean()
    avg_loss = losses.rolling(length, min_periods=length).mean()
    rs = avg_gain / avg_loss.replace(0.0, float("nan"))
    rsi = 100.0 - (100.0 / (1.0 + rs))
    return rsi


def _macd(
    series: pd.Series, fast: int, slow: int, signal: int
) -> tuple[pd.Series, pd.Series, pd.Series]:
    ema_fast = _ema(series, fast)
    ema_slow = _ema(series, slow)
    macd_line = ema_fast - ema_slow
    signal_line = _ema(macd_line, signal)
    histogram = macd_line - signal_line
    return macd_line, signal_line, histogram


def spec_hash(indicators: list[IndicatorSpec]) -> str:
    payload = [
        {
            "kind": i.kind.value,
            "window": i.window,
            "fast": i.fast,
            "slow": i.slow,
            "signal": i.signal,
        }
        for i in indicators
    ]
    raw = json.dumps(payload, sort_keys=True).encode()
    return hashlib.sha256(raw).hexdigest()[:24]


def summarize_series_last(close: pd.Series, name: str) -> dict[str, Any]:
    s = close.dropna()
    if s.empty:
        return {"name": name, "last": None}
    last = float(s.iloc[-1])
    prev = float(s.iloc[-2]) if len(s) > 1 else last
    return {
        "name": name,
        "last": last,
        "prev": prev,
        "delta_pct": round((last / prev - 1.0) * 100, 4) if prev else None,
    }


def compute_indicators(df: pd.DataFrame, specs: list[IndicatorSpec]) -> dict[str, Any]:
    """
    Compute indicators on OHLCV DataFrame (expects columns open,high,low,close,volume).
    Returns compact stats for LLM consumption — not raw series.
    """
    if df.empty:
        return {"error": "empty_ohlcv"}

    out: dict[str, Any] = {}
    close = df["close"].astype(float)

    for spec in specs:
        kind = spec.kind
        if kind == IndicatorKind.SMA:
            w = spec.window or 20
            col = _sma(close, w)
            key = f"SMA_{w}"
            out[key] = summarize_series_last(col, key)
        elif kind == IndicatorKind.EMA:
            w = spec.window or 20
            col = _ema(close, w)
            key = f"EMA_{w}"
            out[key] = summarize_series_last(col, key)
        elif kind == IndicatorKind.RSI:
            w = spec.window or 14
            col = _rsi(close, w)
            key = f"RSI_{w}"
            st = summarize_series_last(col, key)
            if st.get("last") is not None:
                st["interpretation_hint"] = (
                    "oversold"
                    if st["last"] < 30
                    else "overbought"
                    if st["last"] > 70
                    else "neutral_band"
                )
            out[key] = st
        elif kind == IndicatorKind.MACD:
            macd_line, signal_line, histogram = _macd(
                close,
                fast=spec.fast or 12,
                slow=spec.slow or 26,
                signal=spec.signal or 9,
            )
            last_vals = {
                "macd": float(macd_line.iloc[-1]) if pd.notna(macd_line.iloc[-1]) else None,
                "signal": float(signal_line.iloc[-1]) if pd.notna(signal_line.iloc[-1]) else None,
                "histogram": float(histogram.iloc[-1]) if pd.notna(histogram.iloc[-1]) else None,
            }
            out["MACD"] = {"last_values": last_vals, "columns": ["macd", "signal", "histogram"]}

    last_close = float(close.iloc[-1])
    hi = float(df["high"].astype(float).max())
    lo = float(df["low"].astype(float).min())
    vol_mean = (
        float(df["volume"].astype(float).tail(20).mean())
        if len(df) >= 5
        else float(df["volume"].astype(float).mean())
    )

    out["_price_summary"] = {
        "last_close": last_close,
        "range_high": hi,
        "range_low": lo,
        "avg_volume_20d": vol_mean,
        "rows": len(df),
    }
    return out


def ohlcv_compact_stats(df: pd.DataFrame) -> dict[str, Any]:
    """Aggregate OHLCV into token-light facts."""
    if df.empty:
        return {}
    d = df.copy()
    last = d.iloc[-1]
    first = d.iloc[0]
    ret_pct = float((last["close"] / first["close"] - 1.0) * 100) if len(d) > 1 else 0.0
    return {
        "bars": len(d),
        "first_date": str(d.index[0].date()),
        "last_date": str(d.index[-1].date()),
        "period_return_pct": round(ret_pct, 4),
        "last_close": float(last["close"]),
        "high_period": float(d["high"].astype(float).max()),
        "low_period": float(d["low"].astype(float).min()),
    }
