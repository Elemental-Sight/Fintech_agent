"""News + sentiment endpoint."""

from fastapi import APIRouter, Request

from app.agents.news import run_news
from app.schemas.plan import DateSpec, IntentPlan

router = APIRouter(prefix="/v1/news", tags=["news"])


@router.get("/{ticker}")
async def news_for_ticker(ticker: str, request: Request) -> dict:
    redis = getattr(request.app.state, "redis", None)
    plan = IntentPlan(
        raw_message=f"news {ticker}",
        tickers=[ticker.upper()],
        needs_news=True,
        needs_market=False,
        needs_reports=False,
        date_spec=DateSpec(),
    )
    return await run_news(plan, redis)
