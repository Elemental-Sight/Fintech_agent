"""Router / orchestration schemas."""

from datetime import date
from enum import Enum
from pydantic import BaseModel, Field


class DateMode(str, Enum):
    RANGE = "range"
    LAST_DAYS = "last_days"
    LAST_MONTHS = "last_months"


class DateSpec(BaseModel):
    mode: DateMode = DateMode.LAST_MONTHS
    start: date | None = None
    end: date | None = None
    n_days: int | None = Field(default=None, ge=1, le=3650)
    n_months: int | None = Field(default=None, ge=1, le=120)


class IndicatorKind(str, Enum):
    SMA = "sma"
    EMA = "ema"
    RSI = "rsi"
    MACD = "macd"


class IndicatorSpec(BaseModel):
    kind: IndicatorKind
    window: int | None = Field(default=None, ge=2, le=500)
    fast: int | None = Field(default=12, ge=2, le=200)
    slow: int | None = Field(default=26, ge=2, le=300)
    signal: int | None = Field(default=9, ge=2, le=100)


class IntentPlan(BaseModel):
    """Typed contract produced by the Router Agent."""

    raw_message: str
    tickers: list[str] = Field(default_factory=list)
    needs_market: bool = True
    needs_news: bool = False
    needs_reports: bool = False
    sector_hint: str | None = None
    date_spec: DateSpec = Field(default_factory=lambda: DateSpec(mode=DateMode.LAST_MONTHS, n_months=3))
    indicators: list[IndicatorSpec] = Field(
        default_factory=lambda: [
            IndicatorSpec(kind=IndicatorKind.SMA, window=20),
            IndicatorSpec(kind=IndicatorKind.RSI, window=14),
        ]
    )
    needs_advisory: bool = True
