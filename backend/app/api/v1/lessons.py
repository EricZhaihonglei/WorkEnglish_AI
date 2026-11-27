"""课程路由：详情/编辑（S4）/开始/完成。"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.errors import envelope, not_found
from app.db.session import get_db
from app.models import Lesson, User
from app.schemas.learning import ExerciseOut, LessonOut, LessonPatchIn

router = APIRouter(prefix="/lessons", tags=["lessons"])


async def _owned_lesson(db: AsyncSession, user: User, lesson_id: uuid.UUID) -> Lesson:
    lesson = (
        await db.execute(
            select(Lesson).where(Lesson.id == lesson_id, Lesson.user_id == user.id).options(selectinload(Lesson.exercises))
        )
    ).scalar()
    if lesson is None:
        raise not_found("课程不存在。")
    return lesson


@router.get("/{lesson_id}")
async def get_lesson(lesson_id: uuid.UUID, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    lesson = await _owned_lesson(db, user, lesson_id)
    out = LessonOut.model_validate(lesson).model_dump()
    out["exercises"] = [ExerciseOut.model_validate(e).model_dump() for e in lesson.exercises]
    return envelope(out)


@router.patch("/{lesson_id}")
async def patch_lesson(
    lesson_id: uuid.UUID,
    payload: LessonPatchIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """用户可编辑课程内容（产品原则：可编辑；S4 补充 API）。"""
    lesson = await _owned_lesson(db, user, lesson_id)
    data = payload.model_dump(exclude_unset=True)
    if "title" in data and data["title"]:
        lesson.title = data["title"][:200]
    if "objective" in data and data["objective"] is not None:
        lesson.objective = data["objective"][:2000]
    if "content_json" in data and data["content_json"] is not None:
        lesson.content_json = data["content_json"]
    await db.commit()
    await db.refresh(lesson)
    out = LessonOut.model_validate(lesson).model_dump()
    out["exercises"] = [ExerciseOut.model_validate(e).model_dump() for e in lesson.exercises]
    return envelope(out)


@router.post("/{lesson_id}/start")
async def start_lesson(lesson_id: uuid.UUID, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    lesson = await _owned_lesson(db, user, lesson_id)
    if lesson.status == "not_started":
        lesson.status = "in_progress"
        await db.commit()
    return envelope({"lesson_id": str(lesson.id), "status": lesson.status})


@router.post("/{lesson_id}/complete")
async def complete_lesson(lesson_id: uuid.UUID, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    lesson = await _owned_lesson(db, user, lesson_id)
    lesson.status = "completed"
    await db.commit()
    return envelope({"lesson_id": str(lesson.id), "status": lesson.status})
