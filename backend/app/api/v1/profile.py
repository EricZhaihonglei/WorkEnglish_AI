"""个人档案路由。"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.errors import AppError, envelope
from app.db.session import get_db
from app.models import RefreshToken, User, UserProfile
from app.schemas.auth import ProfileOut
from app.schemas.profile import ProfileUpdateIn

router = APIRouter(prefix="/profile", tags=["profile"])


class DeleteAccountIn(BaseModel):
    confirmation: str = Field(min_length=1)


async def _get_profile(db: AsyncSession, user: User) -> UserProfile:
    profile = await db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    return profile  # type: ignore[return-value]


from sqlalchemy import select


@router.get("")
async def get_profile(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    profile = await _get_profile(db, user)
    await db.refresh(profile)
    return envelope(ProfileOut.model_validate(profile).model_dump())


@router.put("")
async def update_profile(
    payload: ProfileUpdateIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    profile = await _get_profile(db, user)
    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        if value is not None:
            setattr(profile, field, value)
    await db.commit()
    await db.refresh(profile)
    return envelope(ProfileOut.model_validate(profile).model_dump())


@router.post("/onboarding/complete")
async def complete_onboarding(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    profile = await _get_profile(db, user)
    profile.onboarding_completed = True
    await db.commit()
    return envelope({"onboarding_completed": True})


@router.delete("/account")
async def delete_account(
    payload: DeleteAccountIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """用户账号删除流程（阶段 10）：软删除 + 吊销全部 Refresh Token。

    需要显式确认字符串（前端要求用户输入 DELETE）；置为 disabled 并撤销所有会话，
    关联数据由管理员的 purge 流程在备份后物理清理（见 docs/DEPLOYMENT.md）。
    """
    if payload.confirmation.strip().upper() != "DELETE":
        raise AppError("VALIDATION_ERROR", "请输入 DELETE 以确认删除账号。", 422)
    user.status = "disabled"
    now = datetime.now(timezone.utc)
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    await db.commit()
    return envelope({"deleted": True, "message": "账号已停用，全部会话已吊销。"})


@router.get("/account/status")
async def account_status(user: User = Depends(get_current_user)) -> dict:
    return envelope({"status": user.status})
