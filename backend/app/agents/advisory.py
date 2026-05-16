"""Advisory Agent — synthesizes compact facts into explainable analysis."""

from __future__ import annotations

import json
import logging
from typing import Any

from app.core.config import get_settings
from app.core.llm import LLMError, chat_completion_json

logger = logging.getLogger(__name__)


ADVISORY_SYSTEM = """You are a Vietnamese equities analyst assistant.
You MUST separate:
- facts: only items explicitly supported by INPUT_JSON
- assumptions: explicit uncertainties or missing data you reasonably infer
- opinions: non-binding views clearly labeled as interpretation

Never guarantee returns. No personalized investment advice.
Output ONLY valid JSON:
{
  "facts": string[],
  "assumptions": string[],
  "opinions": string[],
  "narrative": string,
  "disclaimer_ack": true
}
"""


async def run_advisory(payload: dict[str, Any]) -> dict[str, Any]:
    settings = get_settings()
    compact = json.dumps(payload, ensure_ascii=False, default=str)[:12000]

    if not settings.xai_api_key:
        facts = []
        if "market" in payload:
            m = payload["market"]
            facts.append(f"Ticker {m.get('ticker')}: OHLCV stats {m.get('ohlcv_stats')}")
            facts.append(f"Indicators snapshot present: {bool(m.get('indicators'))}")
        return {
            "facts": facts or ["LLM disabled; returning deterministic stubs only."],
            "assumptions": ["Market data provider accuracy per Yahoo Finance."],
            "opinions": [],
            "narrative": (
                "Configure XAI_API_KEY for narrative synthesis. "
                "Deterministic indicator values are still available under facts.market."
            ),
            "disclaimer_ack": True,
        }

    try:
        data = await chat_completion_json(
            messages=[
                {"role": "system", "content": ADVISORY_SYSTEM},
                {"role": "user", "content": f"INPUT_JSON:\n{compact}"},
            ],
            model=settings.xai_advisory_model,
            temperature=0.25,
            max_tokens=1200,
        )
        return data
    except LLMError as e:
        logger.warning("advisory LLM failed: %s", e)
        return {
            "facts": ["Advisory model unavailable at this moment."],
            "assumptions": [],
            "opinions": [],
            "narrative": str(e),
            "disclaimer_ack": True,
        }
