"""审计日志：重要安全操作（登录失败、删除、改密等）。不记录密码/Token/文档原文。"""
from __future__ import annotations

import uuid
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_job import AuditLog


async def record_audit(
    session: AsyncSession,
    action: str,
    user_id: Optional[uuid.UUID] = None,
    detail: Optional[dict] = None,
    ip: Optional[str] = None,
) -> None:
    session.add(AuditLog(user_id=user_id, action=action, detail=detail or {}, ip=ip))
    await session.commit()
