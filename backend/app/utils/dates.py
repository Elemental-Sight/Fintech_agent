"""Date range resolution for market data."""

from datetime import timedelta

import pandas as pd

from app.schemas.plan import DateMode, DateSpec


def resolve_yahoo_range(spec: DateSpec) -> tuple[str, str]:
    """
    Return (start, end) as ISO date strings for Yahoo Finance daily history.
    End is exclusive in yfinance history(end=...) — we pass end as tomorrow to include today.
    """
    today = pd.Timestamp.now(tz=None).normalize()
    end_dt = today + timedelta(days=1)

    if spec.mode == DateMode.RANGE and spec.start and spec.end:
        start_dt = pd.Timestamp(spec.start)
        end_exclusive = pd.Timestamp(spec.end) + timedelta(days=1)
        return start_dt.strftime("%Y-%m-%d"), end_exclusive.strftime("%Y-%m-%d")

    if spec.mode == DateMode.LAST_DAYS and spec.n_days:
        start_dt = today - timedelta(days=spec.n_days)
        return start_dt.strftime("%Y-%m-%d"), end_dt.strftime("%Y-%m-%d")

    if spec.mode == DateMode.LAST_MONTHS and spec.n_months:
        start_dt = today - pd.DateOffset(months=spec.n_months)
        return start_dt.strftime("%Y-%m-%d"), end_dt.strftime("%Y-%m-%d")

    # default 3 months
    start_dt = today - pd.DateOffset(months=3)
    return start_dt.strftime("%Y-%m-%d"), end_dt.strftime("%Y-%m-%d")
