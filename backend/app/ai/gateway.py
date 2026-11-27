"""AI Gateway：统一入口——预算检查（S7）、调用、Schema 校验、用量日志。"""
from __future__ import annotations

import logging
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional, Type

from pydantic import BaseModel, ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.ai.provider import AIProviderError, LLMProvider
from app.core.config import get_settings
from app.core.errors import AppError
from app.models import AiUsageLog, UserProfile

logger = logging.getLogger(__name__)

ERR_LLM_NOT_CONFIGURED = AppError(
    "LLM_NOT_CONFIGURED",
    "模型服务未配置：请设置 LLM_BASE_URL / LLM_API_KEY / LLM_MODEL（或使用 openai_compatible 兼容服务）。",
    503,
)


async def ensure_daily_budget(session: AsyncSession, user_id: uuid.UUID) -> None:
    """S7：用户级每日 AI Token 预算，超限返回 AI_BUDGET_EXCEEDED。"""
    settings = get_settings()
    profile = await session.scalar(select(UserProfile).where(UserProfile.user_id == user_id))
    budget = (profile.daily_ai_token_budget if profile and profile.daily_ai_token_budget else 0) or settings.default_daily_ai_token_budget
    day_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    used = await session.scalar(
        select(
            func.coalesce(func.sum(AiUsageLog.input_tokens), 0) + func.coalesce(func.sum(AiUsageLog.output_tokens), 0)
        ).where(AiUsageLog.user_id == user_id, AiUsageLog.created_at >= day_start)
    )
    if int(used or 0) >= budget:
        raise AppError("AI_BUDGET_EXCEEDED", "已达今日 AI 使用额度上限，请明日再试或联系管理员调整。", 429)


class AIGateway:
    def __init__(self, provider: LLMProvider):
        self.provider = provider

    @property
    def model(self) -> str:
        return getattr(self.provider, "model", "")

    @property
    def provider_name(self) -> str:
        return getattr(self.provider, "name", "")

    async def generate(
        self,
        *,
        operation: str,
        prompt_version: str,
        system_prompt: str,
        user_prompt: str,
        schema: Type[BaseModel],
        session_factory: Optional[async_sessionmaker] = None,
        user_id: Optional[uuid.UUID] = None,
        task_id: Optional[uuid.UUID] = None,
        max_output_tokens: Optional[int] = None,
        retry_on_output_error: int = 0,
    ) -> BaseModel:
        settings = get_settings()
        attempts = max(0, retry_on_output_error) + 1
        last_err: Optional[Exception] = None
        for attempt in range(attempts):
            started = time.monotonic()
            try:
                raw = await self.provider.generate_structured(
                    operation, system_prompt, user_prompt, max_output_tokens or settings.llm_max_output_tokens
                )
                result = schema.model_validate(raw)
            except AIProviderError as exc:
                await self._log_usage(session_factory, user_id, task_id, operation, prompt_version, "error", f"provider_{exc}", None, started)
                raise AppError("AI_SERVICE_ERROR", "AI 服务暂时不可用，请稍后重试。", 502) from exc
            except ValidationError as exc:
                await self._log_usage(session_factory, user_id, task_id, operation, prompt_version, "error", "AI_OUTPUT_INVALID", None, started)
                last_err = exc
                continue
            latency_ms = int((time.monotonic() - started) * 1000)
            usage = getattr(self.provider, "last_usage", (None, None))
            await self._log_usage(
                session_factory, user_id, task_id, operation, prompt_version, "success", None,
                {"input_tokens": usage[0], "output_tokens": usage[1], "latency_ms": latency_ms},
            )
            return result
        raise AppError("AI_OUTPUT_INVALID", "AI 输出校验失败（已重试），请稍后重试。", 502)

    async def _log_usage(
        self,
        session_factory: Optional[async_sessionmaker],
        user_id: Optional[uuid.UUID],
        task_id: Optional[uuid.UUID],
        operation: str,
        prompt_version: str,
        status: str,
        error_code: Optional[str],
        usage: Optional[dict],
        started: Optional[float] = None,
    ) -> None:
        if session_factory is None:
            return
        try:
            async with session_factory() as session:
                session.add(
                    AiUsageLog(
                        user_id=user_id,
                        task_id=task_id,
                        provider=self.provider_name,
                        model=self.model,
                        operation=operation,
                        prompt_version=prompt_version,
                        input_tokens=(usage or {}).get("input_tokens"),
                        output_tokens=(usage or {}).get("output_tokens"),
                        latency_ms=(usage or {}).get("latency_ms"),
                        status=status,
                        error_code=error_code,
                    )
                )
                await session.commit()
        except Exception:  # 用量日志失败不影响主流程
            logger.warning("写入 ai_usage_logs 失败", exc_info=True)


_gateway: Optional[AIGateway] = None


def get_gateway() -> AIGateway:
    """按配置构建 Gateway；openai_compatible 未配置时抛 LLM_NOT_CONFIGURED。"""
    global _gateway
    if _gateway is None:
        settings = get_settings()
        if settings.llm_provider == "openai_compatible":
            from app.ai.openai_compatible import OpenAICompatibleProvider

            try:
                provider: LLMProvider = OpenAICompatibleProvider()
            except RuntimeError:
                raise ERR_LLM_NOT_CONFIGURED
        else:
            from app.ai.mock import MockProvider

            provider = MockProvider()
        _gateway = AIGateway(provider)
    return _gateway


def reset_gateway() -> None:
    """测试用：配置变更后重置单例。"""
    global _gateway
    _gateway = None
