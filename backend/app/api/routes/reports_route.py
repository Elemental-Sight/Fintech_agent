"""Reports endpoint."""

from fastapi import APIRouter

from app.agents.reports import run_reports

router = APIRouter(prefix="/v1/reports", tags=["reports"])


@router.get("/{ticker}")
async def reports_for_ticker(ticker: str) -> dict:
    return await run_reports(ticker.upper())
