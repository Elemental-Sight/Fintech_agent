"""Financial Report Agent — MVP summaries + risks/opportunities."""

from __future__ import annotations

import json
import logging
import os
from typing import Any

from app.adapters.reports_pdf import fetch_pdf_text, stub_report_summary
from app.core.config import get_settings
from app.core.llm import LLMError, chat_completion_json

logger = logging.getLogger(__name__)


async def run_reports(ticker: str) -> dict[str, Any]:
    """
    MVP: optional REPORT_PDF_URL env var per ticker pattern or global sample.
    Otherwise returns structured stub.
    """
    settings = get_settings()
    url = os.environ.get("REPORT_PDF_URL")

    if not url:
        base = stub_report_summary(ticker)
        if settings.xai_api_key:
            try:
                summary = await chat_completion_json(
                    messages=[
                        {
                            "role": "system",
                            "content": (
                                "Summarize equity research risks/opportunities from bullets. "
                                'Return JSON {"bullets":[], "risks":[], "opportunities":[]} '
                                "without inventing numeric facts."
                            ),
                        },
                        {"role": "user", "content": json.dumps(base)},
                    ],
                    model=settings.xai_router_model,
                    temperature=0,
                    max_tokens=400,
                )
                base.update(summary)
            except LLMError:
                pass
        return base

    try:
        text = await fetch_pdf_text(url)
    except Exception as e:
        logger.warning("PDF fetch failed: %s", e)
        return stub_report_summary(ticker)

    if not settings.xai_api_key:
        return {
            "ticker": ticker,
            "source": url,
            "preview_chars": len(text),
            "note": "Configure XAI_API_KEY for structured extraction.",
        }

    try:
        excerpt = text[:8000]
        data = await chat_completion_json(
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Extract investment-relevant summary from Vietnamese/English "
                        "equity research text. Return JSON "
                        '{"bullets":[], "risks":[], "opportunities":[]} '
                        "Use only supported statements from input."
                    ),
                },
                {"role": "user", "content": excerpt},
            ],
            model=settings.xai_router_model,
            temperature=0,
            max_tokens=600,
        )
        data["ticker"] = ticker
        data["source"] = url
        return data
    except LLMError as e:
        logger.warning("report LLM failed: %s", e)
        return stub_report_summary(ticker)
