"""Adapter protocols for external data providers."""

from typing import Protocol, runtime_checkable

import pandas as pd


@runtime_checkable
class OHLCVProvider(Protocol):
    async def fetch_ohlcv(self, symbol: str, start: str, end: str) -> pd.DataFrame:
        """Return DataFrame with columns open, high, low, close, volume and DatetimeIndex."""
        ...


@runtime_checkable
class TickerMetaProvider(Protocol):
    async def fetch_meta(self, symbol: str) -> dict:
        ...
