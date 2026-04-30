import os
from typing import Any

import httpx
from fastapi import HTTPException

from app.config import get_settings


TASK_MODELS = {
    "parse": "anthropic_parse_model",
    "match": "anthropic_match_model",
    "bid_generation": "anthropic_bid_model",
    "filter": "anthropic_filter_model",
}


def resolve_model(task: str | None = None, model: str | None = None) -> str:
    if model:
        return model
    settings = get_settings()
    if task and task in TASK_MODELS:
        return str(getattr(settings, TASK_MODELS[task]))
    return settings.anthropic_default_model


async def call_claude_text(prompt: str, max_tokens: int = 1000, *, task: str | None = None, model: str | None = None) -> str:
    api_key = os.getenv("ANTHROPIC_API_KEY", "")
    if not api_key:
        raise HTTPException(status_code=503, detail="ANTHROPIC_API_KEY is not configured")

    base_url = os.getenv("ANTHROPIC_BASE_URL", "https://eu.api.anthropic.com").rstrip("/")
    timeout_seconds = float(os.getenv("ANTHROPIC_TIMEOUT_SECONDS", "60"))
    retries = int(os.getenv("ANTHROPIC_RETRIES", "2"))

    payload: dict[str, Any] = {
        "model": resolve_model(task=task, model=model),
        "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": prompt}],
    }
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }

    last_error: Exception | None = None
    for _ in range(retries + 1):
        try:
            async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                response = await client.post(f"{base_url}/v1/messages", headers=headers, json=payload)
                response.raise_for_status()
                result = response.json()
            text = result["content"][0]["text"]
            if not isinstance(text, str) or not text.strip():
                raise HTTPException(status_code=502, detail="Claude API returned empty content")
            return text
        except HTTPException:
            raise
        except httpx.HTTPStatusError as exc:
            last_error = exc
            if 400 <= exc.response.status_code < 500:
                break
        except (httpx.RequestError, KeyError, IndexError, TypeError, ValueError) as exc:
            last_error = exc

    if isinstance(last_error, httpx.HTTPStatusError):
        raise HTTPException(
            status_code=502,
            detail=f"Claude API returned status {last_error.response.status_code}",
        ) from last_error
    raise HTTPException(status_code=502, detail="Claude API request failed") from last_error
