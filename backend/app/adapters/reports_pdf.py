"""Financial report retrieval — MVP uses public IR URLs + optional PDF text."""

from __future__ import annotations

import logging
from typing import Any

import httpx
import fitz  # PyMuPDF

logger = logging.getLogger(__name__)


async def fetch_pdf_text(url: str, max_pages: int = 8, max_chars: int = 12000) -> str:
    """Download PDF and extract text (first N pages)."""
    timeout = httpx.Timeout(60.0)
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        r = await client.get(url)
        r.raise_for_status()
        data = r.content
    doc = fitz.open(stream=data, filetype="pdf")
    parts: list[str] = []
    for i in range(min(doc.page_count, max_pages)):
        parts.append(doc.load_page(i).get_text())
    doc.close()
    text = "\n".join(parts)
    return text[:max_chars]


def stub_report_summary(ticker: str) -> dict[str, Any]:
    """MVP_NOTE: placeholder when no PDF URL is configured."""
    return {
        "ticker": ticker,
        "source": "stub",
        "bullets": [
            "MVP does not yet crawl issuer IR automatically; configure report URLs in production.",
            "Use quarterly/annual filings from the exchange or issuer IR site for diligence.",
        ],
        "risks": ["Data completeness depends on adapter coverage and licensing."],
        "opportunities": ["Formal filings remain the authoritative source for fundamentals."],
    }
