"""OpenAI-compatible 结构化输出 Provider（httpx 实现，带超时/有限重试/退避）。"""
from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import Optional, Tuple

import httpx

from app.ai.provider import AIProviderError
from app.core.config import get_settings

logger = logging.getLogger(__name__)

_RETRYABLE_STATUS = {429, 500, 502, 503, 504}
_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


def _extract_json(content: str) -> dict:
    text = (content or "").strip()
    text = _FENCE.sub("", text).strip()
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return data
        raise AIProviderError("bad_json_type")
    except json.JSONDecodeError:
        # 退化：截取首个 { 到最后一个 }
        start, end = text.find("{"), text.rfind("}")
        if start >= 0 and end > start:
            try:
                data = json.loads(text[start : end + 1])
                if isinstance(data, dict):
                    return data
            except json.JSONDecodeError:
                pass
        raise AIProviderError("bad_json")


class OpenAICompatibleProvider:
    name = "openai_compatible"

    def __init__(self) -> None:
        settings = get_settings()
        if not (settings.llm_base_url and settings.llm_api_key and settings.llm_model):
            raise RuntimeError("LLM_NOT_CONFIGURED")
        self.base_url = settings.llm_base_url.rstrip("/")
        self.api_key = settings.llm_api_key
        self.model = settings.llm_model or ""
        self.last_usage: Tuple[Optional[int], Optional[int]] = (None, None)
        self._client = httpx.AsyncClient(timeout=settings.llm_timeout_seconds)

    async def generate_structured(
        self,
        operation: str,
        system_prompt: str,
        user_prompt: str,
        max_output_tokens: Optional[int] = None,
    ) -> dict:
        settings = get_settings()
        body = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": settings.llm_temperature,
            "max_tokens": max_output_tokens or settings.llm_max_output_tokens,
            "response_format": {"type": "json_object"},
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        last_error = "unknown"
        for attempt in range(settings.llm_max_retries + 1):
            try:
                resp = await self._client.post(f"{self.base_url}/chat/completions", json=body, headers=headers)
            except httpx.TimeoutException:
                last_error = "timeout"
            except httpx.HTTPError as exc:
                last_error = f"http_error:{type(exc).__name__}"
            else:
                if resp.status_code in _RETRYABLE_STATUS:
                    last_error = f"http_{resp.status_code}"
                elif resp.status_code >= 400:
                    raise AIProviderError(f"http_{resp.status_code}")
                else:
                    try:
                        data = resp.json()
                    except ValueError:
                        raise AIProviderError("bad_response")
                    usage = data.get("usage") or {}
                    self.last_usage = (usage.get("prompt_tokens"), usage.get("completion_tokens"))
                    try:
                        content = data["choices"][0]["message"]["content"]
                    except (KeyError, IndexError, TypeError):
                        raise AIProviderError("bad_response")
                    return _extract_json(content)
            if attempt < settings.llm_max_retries:
                await asyncio.sleep(min(2**attempt, 8))
        raise AIProviderError(last_error)
