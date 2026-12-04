"""登录限流：Redis 可用则用 Redis 固定窗口，否则退化为进程内滑动窗口。"""
from __future__ import annotations

import logging
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Optional

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class LoginRateLimiter:
    def __init__(self) -> None:
        settings = get_settings()
        self.limit = settings.rate_limit_login_attempts
        self.window = settings.rate_limit_login_window_seconds
        self._redis = None
        self._mem: Dict[str, Deque[float]] = defaultdict(deque)
        try:
            import redis as redis_lib

            client = redis_lib.Redis.from_url(settings.redis_url, socket_connect_timeout=1, decode_responses=True)
            client.ping()
            self._redis = client
            logger.info("登录限流使用 Redis 存储")
        except Exception:
            logger.info("登录限流使用进程内存储（单进程有效）")

    def _redis_allow(self, key: str) -> bool:
        import redis as redis_lib

        bucket = f"rl:login:{key}:{int(time.time()) // self.window}"
        try:
            count = self._redis.incr(bucket)
            if count == 1:
                self._redis.expire(bucket, self.window + 1)
            return count <= self.limit
        except redis_lib.RedisError:
            return True

    def allow(self, key: str) -> bool:
        """是否允许本次尝试（失败次数计数；成功后调用 reset 清零）。"""
        if self._redis is not None:
            return self._redis_allow(key)
        now = time.time()
        q = self._mem[key]
        while q and now - q[0] > self.window:
            q.popleft()
        return len(q) < self.limit

    def record_failure(self, key: str) -> None:
        if self._redis is not None:
            return
        self._mem[key].append(time.time())

    def reset(self, key: str) -> None:
        if self._redis is not None:
            return
        self._mem.pop(key, None)


_limiter: Optional[LoginRateLimiter] = None


def get_login_limiter() -> LoginRateLimiter:
    global _limiter
    if _limiter is None:
        _limiter = LoginRateLimiter()
    return _limiter


# ---- 通用业务频率限制（阶段 7：对话消息等）----
_generic_limits: Dict[str, Deque[float]] = defaultdict(deque)


def check_rate_limit(key: str, *, limit: int, window_seconds: int) -> None:
    """简单进程内固定窗口限流；超限抛 429。用于对话消息等轻量场景。"""
    from app.core.errors import AppError, ERR_RATE_LIMITED

    now = time.time()
    q = _generic_limits[key]
    while q and now - q[0] > window_seconds:
        q.popleft()
    if len(q) >= limit:
        raise AppError(*ERR_RATE_LIMITED)
    q.append(now)
