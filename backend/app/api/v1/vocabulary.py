"""个人词库与复习路由（阶段 8）。"""
from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.errors import AppError, envelope, not_found
from app.db.base import utcnow
from app.db.session import get_db
from app.models import ReviewRecord, ReviewSchedule, VocabularyItem, Project
from app.schemas.common import parse_pagination
from app.schemas.vocabulary import (
    ReviewRecordOut,
    ReviewScheduleOut,
    ReviewSubmitIn,
    VocabularyCreateIn,
    VocabularyOut,
    VocabularyPatchIn,
)
from app.services.citation import normalize_for_match

router = APIRouter(tags=["vocabulary"])


def _normalize(term: str) -> str:
    return normalize_for_match(term)


def _vocab_out(item: VocabularyItem) -> dict:
    data = VocabularyOut.model_validate(item).model_dump()
    data["collocations_json"] = item.collocations_json or []
    return data


async def _get_owned_item(db: AsyncSession, item_id: uuid.UUID, user_id: uuid.UUID) -> VocabularyItem:
    item = await db.get(VocabularyItem, item_id)
    if item is None or item.user_id != user_id:
        raise not_found("词汇条目不存在。")
    return item


@router.get("/vocabulary")
async def list_vocabulary(
    page: int = 1,
    page_size: int = 20,
    q: Optional[str] = None,
    mastery_status: Optional[str] = None,
    favorite_only: bool = False,
    db: AsyncSession = Depends(get_db),
    user=Depends(get_current_user),
) -> dict:
    page, size, offset = parse_pagination(page, page_size)
    stmt = select(VocabularyItem).where(VocabularyItem.user_id == user.id)
    count_stmt = select(func.count()).select_from(VocabularyItem).where(VocabularyItem.user_id == user.id)
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(VocabularyItem.term.ilike(pattern), VocabularyItem.definition_zh.ilike(pattern))
        )
        count_stmt = count_stmt.where(
            or_(VocabularyItem.term.ilike(pattern), VocabularyItem.definition_zh.ilike(pattern))
        )
    if mastery_status:
        stmt = stmt.where(VocabularyItem.mastery_status == mastery_status)
        count_stmt = count_stmt.where(VocabularyItem.mastery_status == mastery_status)
    if favorite_only:
        stmt = stmt.where(VocabularyItem.is_favorite.is_(True))
        count_stmt = count_stmt.where(VocabularyItem.is_favorite.is_(True))
    total = await db.scalar(count_stmt)
    rows = (
        await db.execute(stmt.order_by(VocabularyItem.created_at.desc()).offset(offset).limit(size))
    ).scalars().all()
    return envelope(
        [_vocab_out(item) for item in rows],
        meta={"page": page, "page_size": size, "total": int(total or 0)},
    )


@router.post("/vocabulary", status_code=201)
async def create_vocabulary(
    payload: VocabularyCreateIn,
    db: AsyncSession = Depends(get_db),
    user=Depends(get_current_user),
) -> dict:
    if payload.project_id is not None:
        project = await db.get(Project, payload.project_id)
        if project is None or project.user_id != user.id:
            raise not_found("项目不存在。")
    normalized = _normalize(payload.term)
    # V1.1 D2：业务层判重（覆盖 project_id 为 NULL 的情况，兼容 SQLite/低版本 PG）
    existing = await db.scalar(
        select(VocabularyItem).where(
            VocabularyItem.user_id == user.id,
            VocabularyItem.normalized_term == normalized,
            VocabularyItem.project_id == payload.project_id,
        )
    )
    if existing:
        return envelope(_vocab_out(existing))
    item = VocabularyItem(
        user_id=user.id,
        project_id=payload.project_id,
        source_lesson_id=payload.source_lesson_id,
        term=payload.term.strip(),
        normalized_term=normalized,
        item_type=payload.item_type,
        part_of_speech=payload.part_of_speech,
        definition_zh=payload.definition_zh,
        definition_en=payload.definition_en,
        example_en=payload.example_en,
        example_zh=payload.example_zh,
        collocations_json=payload.collocations,
        source_references=payload.source_references,
        mastery_status="new",
        is_favorite=False,
    )
    db.add(item)
    await db.commit()
    await db.refresh(item)
    # 创建词条即建立复习计划（当天到期）
    schedule = ReviewSchedule(user_id=user.id, vocabulary_item_id=item.id, due_at=utcnow())
    db.add(schedule)
    await db.commit()
    return envelope(_vocab_out(item))


@router.get("/vocabulary/{item_id}")
async def get_vocabulary(
    item_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user=Depends(get_current_user),
) -> dict:
    item = await _get_owned_item(db, item_id, user.id)
    return envelope(_vocab_out(item))


@router.patch("/vocabulary/{item_id}")
async def patch_vocabulary(
    item_id: uuid.UUID,
    payload: VocabularyPatchIn,
    db: AsyncSession = Depends(get_db),
    user=Depends(get_current_user),
) -> dict:
    item = await _get_owned_item(db, item_id, user.id)
    data = payload.model_dump(exclude_unset=True)
    if "term" in data and data["term"]:
        item.term = data["term"].strip()
        item.normalized_term = _normalize(data["term"])
    for field in ("definition_zh", "definition_en", "example_en", "example_zh", "mastery_status"):
        if field in data and data[field] is not None:
            setattr(item, field, data[field])
    if "collocations" in data and data["collocations"] is not None:
        item.collocations_json = data["collocations"]
    await db.commit()
    await db.refresh(item)
    return envelope(_vocab_out(item))


@router.delete("/vocabulary/{item_id}")
async def delete_vocabulary(
    item_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user=Depends(get_current_user),
) -> dict:
    item = await _get_owned_item(db, item_id, user.id)
    await db.delete(item)
    await db.commit()
    return envelope(None)


@router.post("/vocabulary/{item_id}/favorite")
async def toggle_favorite(
    item_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user=Depends(get_current_user),
) -> dict:
    item = await _get_owned_item(db, item_id, user.id)
    item.is_favorite = not item.is_favorite
    await db.commit()
    await db.refresh(item)
    return envelope(_vocab_out(item))


# ---------- 复习 ----------
@router.get("/reviews/due")
async def list_due_reviews(
    limit: int = 20,
    db: AsyncSession = Depends(get_db),
    user=Depends(get_current_user),
) -> dict:
    limit = min(max(1, limit), 100)
    rows = (
        await db.execute(
            select(ReviewSchedule)
            .where(ReviewSchedule.user_id == user.id, ReviewSchedule.due_at <= utcnow())
            .order_by(ReviewSchedule.due_at.asc())
            .limit(limit)
        )
    ).scalars().all()
    items = []
    for schedule in rows:
        data = ReviewScheduleOut.model_validate(schedule).model_dump()
        item = await db.get(VocabularyItem, schedule.vocabulary_item_id)
        if item:
            data["item"] = _vocab_out(item)
        items.append(data)
    return envelope(items, meta={"total": len(items)})


def _sm2(schedule: ReviewSchedule, rating: str) -> None:
    """基础 SM-2 间隔计算：again 重置，其余按难度系数递增。"""
    ef = schedule.ease_factor
    if rating == "again":
        schedule.repetition_count = 0
        schedule.interval_days = 0.0
        schedule.ease_factor = max(1.3, ef - 0.2)
        schedule.due_at = utcnow() + timedelta(minutes=10)
        return
    if rating == "hard":
        schedule.ease_factor = max(1.3, ef - 0.15)
        interval = 1.0 if schedule.repetition_count == 0 else max(1.0, schedule.interval_days * 1.2)
    elif rating == "good":
        if schedule.repetition_count == 0:
            interval = 1.0
        elif schedule.repetition_count == 1:
            interval = 6.0
        else:
            interval = schedule.interval_days * ef
    else:  # easy
        schedule.ease_factor = ef + 0.15
        interval = 4.0 if schedule.repetition_count == 0 else schedule.interval_days * (ef + 0.3)
    schedule.repetition_count += 1
    schedule.interval_days = round(interval, 2)
    schedule.due_at = utcnow() + timedelta(days=interval)


@router.post("/reviews/{item_id}/submit", status_code=201)
async def submit_review(
    item_id: uuid.UUID,
    payload: ReviewSubmitIn,
    db: AsyncSession = Depends(get_db),
    user=Depends(get_current_user),
) -> dict:
    item = await _get_owned_item(db, item_id, user.id)
    schedule = await db.scalar(
        select(ReviewSchedule).where(
            ReviewSchedule.user_id == user.id, ReviewSchedule.vocabulary_item_id == item.id
        )
    )
    if schedule is None:
        schedule = ReviewSchedule(user_id=user.id, vocabulary_item_id=item.id, due_at=utcnow())
        db.add(schedule)
    _sm2(schedule, payload.rating)
    schedule.last_rating = payload.rating
    schedule.last_reviewed_at = utcnow()
    # 掌握状态随复习推进
    if payload.rating == "again":
        item.mastery_status = "learning"
    elif schedule.repetition_count >= 4:
        item.mastery_status = "mastered"
    elif schedule.repetition_count >= 2:
        item.mastery_status = "reviewing"
    else:
        item.mastery_status = "learning"
    record = ReviewRecord(
        user_id=user.id,
        vocabulary_item_id=item.id,
        rating=payload.rating,
        response_correct=payload.response_correct,
    )
    db.add(record)
    await db.commit()
    await db.refresh(schedule)
    data = ReviewScheduleOut.model_validate(schedule).model_dump()
    data["item"] = _vocab_out(item)
    return envelope(data)


@router.get("/reviews/history")
async def review_history(
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_db),
    user=Depends(get_current_user),
) -> dict:
    page, size, offset = parse_pagination(page, page_size)
    total = await db.scalar(
        select(func.count()).select_from(ReviewRecord).where(ReviewRecord.user_id == user.id)
    )
    rows = (
        await db.execute(
            select(ReviewRecord)
            .where(ReviewRecord.user_id == user.id)
            .order_by(ReviewRecord.reviewed_at.desc())
            .offset(offset)
            .limit(size)
        )
    ).scalars().all()
    return envelope(
        [ReviewRecordOut.model_validate(r).model_dump() for r in rows],
        meta={"page": page, "page_size": size, "total": int(total or 0)},
    )
