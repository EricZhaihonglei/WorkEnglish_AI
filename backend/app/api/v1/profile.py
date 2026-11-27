"""个人档案路由。"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.errors import envelope
from app.db.session import get_db
from app.models import User, UserProfile
from app.schemas.auth import ProfileOut
from app.schemas.profile import ProfileUpdateIn

router = APIRouter(prefix="/profile", tags=["profile"])


async def _get_profile(db: AsyncSession, user: User) -> UserProfile:
    profile = await db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    return profile  # type: ignore[return-value]


from sqlalchemy import select  # noqa: E402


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
