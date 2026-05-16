"""RSS feed ingestion for Vietnamese financial news (MVP)."""

from __future__ import annotations

import logging
from typing import Any

import feedparser
import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


async def fetch_feed_entries(url: str, timeout: float = 15.0) -> list[dict[str, Any]]:
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        r = await client.get(url)
        r.raise_for_status()
        raw = r.content
    parsed = feedparser.parse(raw)
    out: list[dict[str, Any]] = []
    for e in parsed.entries[:40]:
        title = getattr(e, "title", "") or ""
        link = getattr(e, "link", "") or ""
        published = getattr(e, "published", None) or getattr(e, "updated", "")
        summary = ""
        if hasattr(e, "summary"):
            summary = e.summary
        elif hasattr(e, "description"):
            summary = e.description
        out.append(
            {
                "title": title,
                "link": link,
                "published": str(published),
                "summary": summary[:800],
            }
        )
    return out


async def aggregate_rss(urls: list[str]) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for u in urls:
        try:
            part = await fetch_feed_entries(u)
            entries.extend(part)
        except Exception as e:
            logger.warning("RSS fetch failed %s: %s", u, e)
    # crude de-dupe by link
    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    for e in entries:
        lk = e.get("link") or e.get("title")
        if lk in seen:
            continue
        seen.add(str(lk))
        unique.append(e)
    return unique[:60]


def filter_by_ticker_or_sector(
    entries: list[dict[str, Any]],
    ticker: str | None,
    sector_hint: str | None,
) -> list[dict[str, Any]]:
    """Keep rows mentioning ticker or sector keywords (MVP heuristic)."""
    t = (ticker or "").upper()
    sec = (sector_hint or "").lower()
    bank_kw = ("bank", "ngân hàng", "bidv", "vietcombank", "techcombank", "vpbank")
    out: list[dict[str, Any]] = []
    for e in entries:
        blob = f"{e.get('title','')} {e.get('summary','')}".lower()
        if t and t.lower() in blob:
            out.append(e)
            continue
        if sec and sec in blob:
            out.append(e)
            continue
        if sec == "bank" or sec == "banks":
            if any(k in blob for k in bank_kw):
                out.append(e)
    return out[:25]


def configured_feed_urls() -> list[str]:
    s = get_settings()
    return [u.strip() for u in s.rss_feed_urls.split(",") if u.strip()]
