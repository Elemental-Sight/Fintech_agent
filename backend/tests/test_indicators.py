import pandas as pd

from app.indicators.compute import compute_indicators
from app.schemas.plan import IndicatorKind, IndicatorSpec


def test_sma_rsi_macd_smoke():
    idx = pd.date_range("2024-01-01", periods=80, freq="D")
    df = pd.DataFrame(
        {
            "open": range(80),
            "high": range(80),
            "low": range(80),
            "close": range(80),
            "volume": [1_000_000] * 80,
        },
        index=idx,
    )
    specs = [
        IndicatorSpec(kind=IndicatorKind.SMA, window=10),
        IndicatorSpec(kind=IndicatorKind.RSI, window=14),
        IndicatorSpec(kind=IndicatorKind.MACD),
    ]
    out = compute_indicators(df, specs)
    assert "SMA_10" in out
    assert out["SMA_10"]["last"] is not None
    assert "RSI_14" in out
    assert "MACD" in out
