"""管理员接口（阶段 10）：用户管理与平台统计，仅 role=admin 可访问。"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.errors import AppError, envelope, not_found
from app.db.session import get_db
from app.models import RefreshToken, User

router = APIRouter(prefix="/admin", tags=["admin"])


async def _require_admin(user: User) -> None:
    if user.role != "admin":
        raise AppError("FORBIDDEN", "需要管理员权限。", 403)


@router.get("/users")
async def list_users(
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    await _require_admin(user)
    page = max(1, page)
    size = min(max(1, page_size), 100)
    total = await db.scalar(select(func.count()).select_from(User))
    rows = (
        await db.execute(
            select(User).order_by(User.created_at.desc()).offset((page - 1) * size).limit(size)
        )
    ).scalars().all()
    items = [
        {
            "id": str(u.id),
            "email": u.email,
            "role": u.role,
            "status": u.status,
            "created_at": u.created_at.isoformat() if u.created_at else None,
        }
        for u in rows
    ]
    return envelope(items, meta={"page": page, "page_size": size, "total": int(total or 0)})


@router.get("/stats")
async def platform_stats(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    await _require_admin(user)
    total = await db.scalar(select(func.count()).select_from(User))
    active = await db.scalar(select(func.count()).select_from(User).where(User.status == "active"))
    admins = await db.scalar(select(func.count()).select_from(User).where(User.role == "admin"))
    return envelope({
        "users_total": int(total or 0),
        "users_active": int(active or 0),
        "admins": int(admins or 0),
    })


@router.patch("/users/{user_id}/status")
async def set_user_status(
    user_id: uuid.UUID,
    payload: dict,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    await _require_admin(user)
    target = await db.get(User, user_id)
    if target is None:
        raise not_found("用户不存在。")
    status = payload.get("status")
    if status not in ("active", "disabled"):
        raise AppError("VALIDATION_ERROR", "status 必须为 active 或 disabled。", 422)
    target.status = status
    if status == "disabled":
        from app.db.base import utcnow

        await db.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == target.id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=utcnow())
        )
    await db.commit()
    return envelope({"id": str(target.id), "status": target.status})
