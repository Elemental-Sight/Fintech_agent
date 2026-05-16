"""xAI Grok client (OpenAI-compatible chat completions)."""

from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


class LLMError(RuntimeError):
    pass


async def chat_completion_json(
    *,
    messages: list[dict[str, str]],
    model: str,
    settings: Settings | None = None,
    temperature: float = 0.2,
    max_tokens: int = 2048,
) -> dict[str, Any]:
    """Call Grok with JSON-oriented instructions; parse response as JSON object."""
    settings = settings or get_settings()
    if not settings.xai_api_key:
        raise LLMError("XAI_API_KEY is not configured")

    url = f"{settings.xai_base_url.rstrip('/')}/chat/completions"
    # PERFORMANCE_NOTE: JSON mode reduces repair prompts downstream.
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "response_format": {"type": "json_object"},
    }
    headers = {
        "Authorization": f"Bearer {settings.xai_api_key}",
        "Content-Type": "application/json",
    }
    timeout = httpx.Timeout(settings.http_timeout_seconds)
    async with httpx.AsyncClient(timeout=timeout) as client:
        r = await client.post(url, headers=headers, json=payload)
        if r.status_code >= 400:
            logger.warning("LLM error %s: %s", r.status_code, r.text[:500])
            raise LLMError(f"xAI HTTP {r.status_code}")

        data = r.json()
    try:
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError) as e:
        raise LLMError("Malformed LLM response") from e

    content_stripped = content.strip()
    try:
        return json.loads(content_stripped)
    except json.JSONDecodeError:
        # Some models wrap JSON in markdown fences
        if "```" in content_stripped:
            inner = content_stripped.split("```", 2)
            if len(inner) >= 2:
                maybe = inner[1].removeprefix("json").strip()
                return json.loads(maybe)
        raise


async def chat_completion_text(
    *,
    messages: list[dict[str, str]],
    model: str,
    settings: Settings | None = None,
    temperature: float = 0.3,
    max_tokens: int = 1200,
) -> str:
    settings = settings or get_settings()
    if not settings.xai_api_key:
        raise LLMError("XAI_API_KEY is not configured")

    url = f"{settings.xai_base_url.rstrip('/')}/chat/completions"
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    headers = {
        "Authorization": f"Bearer {settings.xai_api_key}",
        "Content-Type": "application/json",
    }
    timeout = httpx.Timeout(settings.http_timeout_seconds)
    async with httpx.AsyncClient(timeout=timeout) as client:
        r = await client.post(url, headers=headers, json=payload)
        if r.status_code >= 400:
            raise LLMError(f"xAI HTTP {r.status_code}: {r.text[:300]}")

        data = r.json()
    return data["choices"][0]["message"]["content"]
