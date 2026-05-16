"""Router Agent — intent detection and task decomposition."""

from __future__ import annotations

import logging
import re
from typing import Any

from app.core.config import get_settings
from app.core.llm import LLMError, chat_completion_json
from app.schemas.plan import DateMode, DateSpec, IndicatorKind, IndicatorSpec, IntentPlan

logger = logging.getLogger(__name__)

# MVP_NOTE: heuristic list of common VN equity tickers for disambiguation (extend over time).
KNOWN_TICKERS = frozenset(
    {
        "VCB",
        "FPT",
        "HPG",
        "MWG",
        "VHM",
        "VIC",
        "VNM",
        "SSI",
        "GAS",
        "PLX",
        "MSN",
        "VRE",
        "TCB",
        "VPB",
        "MBB",
        "CTG",
        "ACB",
        "STB",
    }
)


def _extract_tickers(text: str) -> list[str]:
    raw = re.findall(r"\b[A-Z]{3,5}\b", text.upper())
    out: list[str] = []
    for t in raw:
        if t in KNOWN_TICKERS or (len(t) >= 3 and len(t) <= 4):
            if t not in out:
                out.append(t)
    return out[:8]


def _extract_indicators(text: str) -> list[IndicatorSpec]:
    specs: list[IndicatorSpec] = []
    upper = text.upper()

    def num_after(prefix: str) -> int | None:
        m = re.search(rf"{prefix}\s*(\d{{1,3}})", upper)
        if m:
            return int(m.group(1))
        return None

    if "SMA" in upper or "đường SMA" in text.upper():
        w = num_after("SMA") or 20
        specs.append(IndicatorSpec(kind=IndicatorKind.SMA, window=w))
        m2 = list(re.finditer(r"SMA\s*(\d{1,3})", upper))
        if len(m2) >= 2:
            specs.append(IndicatorSpec(kind=IndicatorKind.SMA, window=int(m2[1].group(1))))

    if "EMA" in upper:
        w = num_after("EMA") or 20
        specs.append(IndicatorSpec(kind=IndicatorKind.EMA, window=w))

    if "RSI" in upper:
        w = num_after("RSI") or 14
        specs.append(IndicatorSpec(kind=IndicatorKind.RSI, window=w))

    if "MACD" in upper:
        # MVP_NOTE: full MACD param parsing deferred; use standard 12/26/9.
        specs.append(
            IndicatorSpec(kind=IndicatorKind.MACD, fast=12, slow=26, signal=9),
        )

    if not specs:
        specs = [
            IndicatorSpec(kind=IndicatorKind.SMA, window=20),
            IndicatorSpec(kind=IndicatorKind.RSI, window=14),
        ]
    return specs


def _extract_date_spec(text: str) -> DateSpec:
    lower = text.lower()
    # Vietnamese / English rough patterns
    m = re.search(r"last\s+(\d+)\s+months?", lower)
    if m:
        return DateSpec(mode=DateMode.LAST_MONTHS, n_months=int(m.group(1)))

    m = re.search(r"(\d+)\s+tháng", text.lower())
    if m:
        return DateSpec(mode=DateMode.LAST_MONTHS, n_months=int(m.group(1)))

    m = re.search(r"last\s+(\d+)\s+days?", lower)
    if m:
        return DateSpec(mode=DateMode.LAST_DAYS, n_days=int(m.group(1)))

    m = re.search(r"(\d+)\s+ngày", text.lower())
    if m:
        return DateSpec(mode=DateMode.LAST_DAYS, n_days=int(m.group(1)))

    m = re.search(
        r"from\s+(\d{4}-\d{2}-\d{2})\s+to\s+(\d{4}-\d{2}-\d{2})",
        lower,
    )
    if m:
        from datetime import date

        return DateSpec(
            mode=DateMode.RANGE,
            start=date.fromisoformat(m.group(1)),
            end=date.fromisoformat(m.group(2)),
        )

    return DateSpec(mode=DateMode.LAST_MONTHS, n_months=3)


def _sector_hint(text: str) -> str | None:
    lower = text.lower()
    if "bank" in lower or "ngân hàng" in text.lower():
        return "bank"
    if "steel" in lower or "thép" in text.lower():
        return "steel"
    if "retail" in lower or "bán lẻ" in text.lower():
        return "retail"
    return None


def heuristic_plan(message: str) -> IntentPlan:
    tickers = _extract_tickers(message)
    lower = message.lower()
    upper = message.upper()
    needs_news = any(
        k in lower for k in ("news", "tin", "sentiment", "cảm xúc", "thị trường chung", "sector")
    )
    needs_reports = any(k in lower for k in ("report", "báo cáo", "pdf", "annual", "quarter"))
    sector = _sector_hint(message)
    if sector:
        needs_news = True

    # PERFORMANCE_NOTE: skip Yahoo OHLCV when the query looks purely news/sentiment-only.
    technical_kw = any(
        k in upper for k in ("SMA", "EMA", "RSI", "MACD", "INDICATOR", "OHLC", "CHỈ BÁO")
    )
    news_like = any(k in lower for k in ("news", "tin ", "sentiment", "cảm xúc", "sector"))
    needs_market = True
    if news_like and not technical_kw and not needs_reports:
        needs_market = False

    return IntentPlan(
        raw_message=message,
        tickers=tickers,
        needs_market=needs_market,
        needs_news=needs_news or bool(sector),
        needs_reports=needs_reports,
        sector_hint=sector,
        date_spec=_extract_date_spec(message),
        indicators=_extract_indicators(message),
        needs_advisory=True,
    )


ROUTER_JSON_PROMPT = """You are a routing engine for Vietnamese stock queries.
Return ONLY valid JSON:
{
  "tickers": string[],
  "needs_market": boolean,
  "needs_news": boolean,
  "needs_reports": boolean,
  "sector_hint": string | null,
  "date": {
    "mode": "range" | "last_days" | "last_months",
    "start": "YYYY-MM-DD" | null,
    "end": "YYYY-MM-DD" | null,
    "n_days": number | null,
    "n_months": number | null
  },
  "indicators": [{"kind":"sma"|"ema"|"rsi"|"macd","window":number|null,"fast":number|null,"slow":number|null,"signal":number|null}]
}
Rules: tickers are uppercase VN symbols without .VN. Default indicators SMA 20 and RSI 14 if user unspecified.
"""


async def llm_plan(message: str) -> IntentPlan | None:
    settings = get_settings()
    if not settings.xai_api_key:
        return None
    try:
        data: dict[str, Any] = await chat_completion_json(
            messages=[
                {"role": "system", "content": ROUTER_JSON_PROMPT},
                {"role": "user", "content": message[:4000]},
            ],
            model=settings.xai_router_model,
            temperature=0,
            max_tokens=600,
        )
        ds = data.get("date") or {}
        mode = ds.get("mode", "last_months")
        date_spec = DateSpec(
            mode=DateMode(mode) if mode in DateMode._value2member_map_ else DateMode.LAST_MONTHS,
            start=ds.get("start"),
            end=ds.get("end"),
            n_days=ds.get("n_days"),
            n_months=ds.get("n_months") or 3,
        )
        inds_raw = data.get("indicators") or []
        indicators: list[IndicatorSpec] = []
        for ir in inds_raw[:12]:
            try:
                kind_raw = str(ir.get("kind", "sma")).lower()
                indicators.append(
                    IndicatorSpec(
                        kind=IndicatorKind(kind_raw),
                        window=ir.get("window"),
                        fast=ir.get("fast"),
                        slow=ir.get("slow"),
                        signal=ir.get("signal"),
                    )
                )
            except Exception:
                continue
        if not indicators:
            indicators = heuristic_plan(message).indicators

        return IntentPlan(
            raw_message=message,
            tickers=list(dict.fromkeys(data.get("tickers") or [])),
            needs_market=bool(data.get("needs_market", True)),
            needs_news=bool(data.get("needs_news")),
            needs_reports=bool(data.get("needs_reports")),
            sector_hint=data.get("sector_hint"),
            date_spec=date_spec,
            indicators=indicators,
            needs_advisory=True,
        )
    except LLMError as e:
        logger.warning("LLM router fallback: %s", e)
        return None


async def build_intent_plan(message: str) -> IntentPlan:
    """Prefer LLM router when configured; fallback to fast heuristics."""
    plan = await llm_plan(message)
    if plan is not None and plan.tickers:
        return plan
    if plan is not None and not plan.tickers:
        h = heuristic_plan(message)
        plan.tickers = h.tickers
        return plan
    return heuristic_plan(message)
