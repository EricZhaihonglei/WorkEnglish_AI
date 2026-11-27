"""统一错误模型与响应格式：{data, meta, error}。"""
from __future__ import annotations

from typing import Any, Optional

from app.core.logging import get_request_id


class AppError(Exception):
    """业务错误：带稳定错误码，供前端展示与处理。"""

    def __init__(self, code: str, message: str, status_code: int = 400, details: Optional[dict] = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}


# ---- 常用错误码 ----
ERR_NOT_AUTHENTICATED = ("NOT_AUTHENTICATED", "未登录或登录已过期，请重新登录。", 401)
ERR_FORBIDDEN = ("FORBIDDEN", "无权访问该资源。", 403)
ERR_NOT_FOUND = ("NOT_FOUND", "资源不存在。", 404)
ERR_VALIDATION = ("VALIDATION_ERROR", "输入参数不合法。", 422)
ERR_RATE_LIMITED = ("RATE_LIMITED", "请求过于频繁，请稍后再试。", 429)
ERR_INTERNAL = ("INTERNAL_ERROR", "服务器内部错误，请稍后重试。", 500)


def not_authenticated() -> AppError:
    return AppError(*ERR_NOT_AUTHENTICATED)


def forbidden() -> AppError:
    return AppError(*ERR_FORBIDDEN)


def not_found(message: str = ERR_NOT_FOUND[1]) -> AppError:
    return AppError(ERR_NOT_FOUND[0], message, ERR_NOT_FOUND[2])


def envelope(data: Any = None, meta: Optional[dict] = None) -> dict:
    m = {"request_id": get_request_id()}
    if meta:
        m.update(meta)
    return {"data": data, "meta": m, "error": None}


def error_body(code: str, message: str, details: Optional[dict] = None) -> dict:
    return {
        "data": None,
        "meta": {"request_id": get_request_id()},
        "error": {"code": code, "message": message, "details": details or {}},
    }
