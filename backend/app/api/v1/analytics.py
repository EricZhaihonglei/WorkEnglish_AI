"""学习报告路由（阶段 9）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.errors import envelope
from app.db.session import get_db
from app.services.analytics import build_overview, build_progress, build_trends, build_weaknesses

router = APIRouter(tags=["analytics"])


@router.get("/analytics/overview")
async def overview(
    days: int = 30,
    db: AsyncSession = Depends(get_db),
    user=Depends(get_current_user),
) -> dict:
    days = min(max(1, days), 365)
    return envelope(await build_overview(db, user.id, days))


@router.get("/analytics/trends")
async def trends(
    days: int = 30,
    db: AsyncSession = Depends(get_db),
    user=Depends(get_current_user),
) -> dict:
    days = min(max(1, days), 90)
    return envelope(await build_trends(db, user.id, days))


@router.get("/analytics/weaknesses")
async def weaknesses(
    db: AsyncSession = Depends(get_db),
    user=Depends(get_current_user),
) -> dict:
    return envelope(await build_weaknesses(db, user.id))


@router.get("/analytics/progress")
async def progress(
    db: AsyncSession = Depends(get_db),
    user=Depends(get_current_user),
) -> dict:
    return envelope(await build_progress(db, user.id))
