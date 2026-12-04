"""学习报告聚合（阶段 9）：所有数字从原始记录复算，无数据返回空。"""
from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import ensure_aware
from app.models import (
    Conversation,
    Exercise,
    LearningPlan,
    Lesson,
    PracticeRecord,
    ReviewRecord,
    ReviewSchedule,
    VocabularyItem,
)

DIMENSION_KEYS = [
    "task_completion", "technical_accuracy", "grammar_accuracy", "naturalness", "technical_vocabulary"
]


def _day_key(dt: datetime) -> str:
    dt = ensure_aware(dt) or datetime.now(timezone.utc)
    return dt.astimezone(timezone.utc).date().isoformat()


async def build_overview(session: AsyncSession, user_id: uuid.UUID, days: int) -> Dict[str, Any]:
    since = datetime.now(timezone.utc) - timedelta(days=days)
    plans = (await session.execute(select(LearningPlan).where(LearningPlan.user_id == user_id))).scalars().all()
    lessons = (await session.execute(select(Lesson).where(Lesson.user_id == user_id))).scalars().all()
    practice = (
        await session.execute(select(PracticeRecord).where(PracticeRecord.user_id == user_id))
    ).scalars().all()
    vocab = (
        await session.execute(select(VocabularyItem).where(VocabularyItem.user_id == user_id))
    ).scalars().all()
    conversations = (
        await session.execute(select(Conversation).where(Conversation.user_id == user_id))
    ).scalars().all()
    recent_practice = sum(1 for r in practice if ensure_aware(r.submitted_at) and ensure_aware(r.submitted_at) >= since)

    # 主观题五维均分（从 score_json 复算）
    dim_totals: Dict[str, list[int]] = defaultdict(list)
    for r in practice:
        for key in DIMENSION_KEYS:
            entry = (r.score_json or {}).get(key) or {}
            if entry.get("status") == "assessed" and isinstance(entry.get("score"), (int, float)):
                dim_totals[key].append(int(entry["score"]))
    dimensions = {
        key: round(sum(vals) / len(vals), 2) if vals else None
        for key, vals in dim_totals.items()
    }

    return {
        "period_days": days,
        "stats": {
            "plans": len(plans),
            "lessons_completed": sum(1 for l in lessons if l.status == "completed"),
            "lessons_total": len(lessons),
            "practice_count": len(practice),
            "practice_in_period": recent_practice,
            "conversations": len(conversations),
            "conversations_completed": sum(1 for c in conversations if c.status == "completed"),
            "vocabulary_count": len(vocab),
            "vocabulary_mastered": sum(1 for v in vocab if v.mastery_status == "mastered"),
            "vocabulary_favorites": sum(1 for v in vocab if v.is_favorite),
        },
        "dimensions": dimensions,
        "has_data": bool(plans or lessons or practice or vocab or conversations),
    }


async def build_trends(session: AsyncSession, user_id: uuid.UUID, days: int) -> Dict[str, Any]:
    """按 UTC 日期统计练习次数（从 practice_records 复算，无数据返回空列表）。"""
    since = datetime.now(timezone.utc) - timedelta(days=days)
    rows = (
        await session.execute(
            select(PracticeRecord.submitted_at).where(
                PracticeRecord.user_id == user_id, PracticeRecord.submitted_at >= since
            )
        )
    ).scalars().all()
    counts: Dict[str, int] = defaultdict(int)
    for submitted in rows:
        counts[_day_key(submitted)] += 1
    series = [
        {"date": (date.today() - timedelta(days=i)).isoformat(), "count": counts.get((date.today() - timedelta(days=i)).isoformat(), 0)}
        for i in range(days - 1, -1, -1)
    ]
    return {"period_days": days, "series": series, "has_data": bool(rows)}


async def build_weaknesses(session: AsyncSession, user_id: uuid.UUID) -> Dict[str, Any]:
    """常见错误：从主观题反馈的 critical_errors 汇总词频。"""
    records = (
        await session.execute(select(PracticeRecord).where(PracticeRecord.user_id == user_id))
    ).scalars().all()
    counter: Dict[str, int] = defaultdict(int)
    for r in records:
        for err in (r.feedback_json or {}).get("critical_errors", []) or []:
            key = str(err).strip()
            if key:
                counter[key] += 1
    items = [{"issue": k, "count": v} for k, v in sorted(counter.items(), key=lambda x: -x[1])]
    return {"items": items[:20], "has_data": bool(items)}


async def build_progress(session: AsyncSession, user_id: uuid.UUID) -> Dict[str, Any]:
    """课程与词汇进度。"""
    plans = (await session.execute(select(LearningPlan).where(LearningPlan.user_id == user_id))).scalars().all()
    plan_ids = [p.id for p in plans]
    lessons = (await session.execute(select(Lesson).where(Lesson.user_id == user_id))).scalars().all()
    by_plan: Dict[str, Dict[str, int]] = defaultdict(lambda: {"total": 0, "completed": 0})
    for l in lessons:
        key = str(l.learning_plan_id)
        by_plan[key]["total"] += 1
        if l.status == "completed":
            by_plan[key]["completed"] += 1
    courses = [
        {
            "plan_id": str(p.id),
            "title": p.title,
            "total": by_plan[str(p.id)]["total"],
            "completed": by_plan[str(p.id)]["completed"],
        }
        for p in plans
    ]
    vocab = (
        await session.execute(select(VocabularyItem).where(VocabularyItem.user_id == user_id))
    ).scalars().all()
    mastery: Dict[str, int] = defaultdict(int)
    for v in vocab:
        mastery[v.mastery_status] += 1
    due = await session.scalar(
        select(ReviewSchedule).where(
            ReviewSchedule.user_id == user_id, ReviewSchedule.due_at <= datetime.now(timezone.utc)
        ).limit(1)
    )
    return {
        "courses": courses,
        "vocabulary_mastery": dict(mastery),
        "reviews_due": bool(due),
        "has_data": bool(courses or vocab),
    }
