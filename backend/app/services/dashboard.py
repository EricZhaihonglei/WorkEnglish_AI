"""Dashboard 聚合：全部来自真实记录，空数据返回空状态（不造假数据）。"""
from __future__ import annotations

import uuid
from typing import Any, Dict

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Document,
    Exercise,
    LearningPlan,
    Lesson,
    PracticeRecord,
    Project,
)


async def build_dashboard_summary(session: AsyncSession, user_id: uuid.UUID) -> Dict[str, Any]:
    projects_count = await session.scalar(
        select(func.count()).select_from(Project).where(Project.user_id == user_id, Project.status == "active")
    )
    documents_count = await session.scalar(
        select(func.count()).select_from(Document).where(Document.user_id == user_id, Document.status == "completed")
    )
    plans_count = await session.scalar(
        select(func.count()).select_from(LearningPlan).where(LearningPlan.user_id == user_id)
    )
    lessons_completed = await session.scalar(
        select(func.count()).select_from(Lesson).where(Lesson.user_id == user_id, Lesson.status == "completed")
    )
    practice_count = await session.scalar(
        select(func.count()).select_from(PracticeRecord).where(PracticeRecord.user_id == user_id)
    )

    resume_row = (
        await session.execute(
            select(Lesson, LearningPlan.title)
            .join(LearningPlan, Lesson.learning_plan_id == LearningPlan.id)
            .where(Lesson.user_id == user_id, Lesson.status == "in_progress")
            .order_by(Lesson.updated_at.desc())
            .limit(1)
        )
    ).first()

    recommended_row = (
        await session.execute(
            select(Lesson, LearningPlan.title)
            .join(LearningPlan, Lesson.learning_plan_id == LearningPlan.id)
            .where(Lesson.user_id == user_id, Lesson.status == "not_started")
            .order_by(LearningPlan.created_at.desc(), Lesson.order_index.asc())
            .limit(1)
        )
    ).first()

    recent_records_rows = (
        await session.execute(
            select(PracticeRecord, Exercise.exercise_type)
            .join(Exercise, PracticeRecord.exercise_id == Exercise.id, isouter=True)
            .where(PracticeRecord.user_id == user_id)
            .order_by(PracticeRecord.submitted_at.desc())
            .limit(5)
        )
    ).all()
    recent_records = [
        {
            "id": str(rec.id),
            "exercise_id": str(rec.exercise_id) if rec.exercise_id else None,
            "exercise_type": ex_type or "unknown",
            "answer_snippet": (rec.answer_text or "")[:80],
            "response_correct": rec.response_correct,
            "submitted_at": rec.submitted_at.isoformat() if rec.submitted_at else None,
        }
        for rec, ex_type in recent_records_rows
    ]

    recent_documents_rows = (
        await session.execute(
            select(Document)
            .where(Document.user_id == user_id)
            .order_by(Document.created_at.desc())
            .limit(3)
        )
    ).scalars().all()
    recent_documents = [
        {
            "id": str(d.id),
            "project_id": str(d.project_id),
            "original_filename": d.original_filename,
            "status": d.status,
            "created_at": d.created_at.isoformat() if d.created_at else None,
        }
        for d in recent_documents_rows
    ]

    def _lesson_payload(lesson: Lesson, plan_title: str) -> Dict[str, Any]:
        return {
            "lesson_id": str(lesson.id),
            "plan_title": plan_title,
            "lesson_title": lesson.title,
            "estimated_minutes": lesson.estimated_minutes,
        }

    return {
        "stats": {
            "projects": int(projects_count or 0),
            "documents_completed": int(documents_count or 0),
            "plans": int(plans_count or 0),
            "lessons_completed": int(lessons_completed or 0),
            "practice_count": int(practice_count or 0),
        },
        "resume_task": _lesson_payload(*resume_row) if resume_row else None,
        "recommended_task": _lesson_payload(*recommended_row) if recommended_row else None,
        "recent_records": recent_records,
        "recent_documents": recent_documents,
    }
