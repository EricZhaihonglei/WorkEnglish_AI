"""LLM Provider 协议与内部异常。业务代码只依赖本协议，不接触具体 SDK。"""
from __future__ import annotations

from typing import Optional, Protocol, Tuple, runtime_checkable


class AIProviderError(Exception):
    """Provider 层内部异常（网络/协议/解析），由 Gateway 统一转换为业务错误。"""


@runtime_checkable
class LLMProvider(Protocol):
    name: str
    model: str
    last_usage: Tuple[Optional[int], Optional[int]]

    async def generate_structured(
        self,
        operation: str,
        system_prompt: str,
        user_prompt: str,
        max_output_tokens: Optional[int] = None,
    ) -> dict: ...
