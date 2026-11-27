"""学习计划路由：生成（D3 幂等）/ 列表 / 详情 / 更新 / 删除。"""
from __future__ import annotations

import hashlib
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy import delete as sa_delete
from sqlalchemy import func, select, update
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.errors import AppError, envelope, not_found
from app.db.session import get_db
from app.models import AiJob, Document, Exercise, LearningPlan, LearningPlanDocument, Lesson, PracticeRecord, User
from app.schemas.common import JobOut, parse_pagination
from app.schemas.learning import GeneratePlanIn, LessonSummaryOut, PlanDetailOut, PlanOut
from app.services.job_dispatch import dispatch_job

router = APIRouter(prefix="/learning-plans", tags=["learning-plans"])


async def _owned_plan(db: AsyncSession, user: User, plan_id: uuid.UUID) -> LearningPlan:
    plan = (
        await db.execute(
            select(LearningPlan)
            .where(LearningPlan.id == plan_id, LearningPlan.user_id == user.id)
            .options(selectinload(LearningPlan.lessons))
        )
    ).scalar()
    if plan is None:
        raise not_found("学习计划不存在。")
    return plan


@router.post("/generate", status_code=202)
async def generate_plan(
    payload: GeneratePlanIn,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    from app.models import Project

    project = await db.get(Project, payload.project_id)
    if project is None or project.user_id != user.id:
        raise not_found("项目不存在。")
    docs = (
        await db.execute(
            select(Document).where(
                Document.id.in_(payload.document_ids),
                Document.user_id == user.id,
                Document.project_id == project.id,
            )
        )
    ).scalars().all()
    if len(docs) != len(set(payload.document_ids)):
        raise not_found("所选文档不存在或不属于该项目。")
    if any(d.status != "completed" for d in docs):
        raise AppError("DOCUMENT_NOT_READY", "所选文档尚未完成解析，请等待解析完成后再生成课程。", 409)

    # D3：幂等键 = 用户 + 项目 + 文档集合 + 生成参数
    key_material = "|".join(
        [
            str(user.id),
            str(project.id),
            ",".join(sorted(str(d) for d in payload.document_ids)),
            payload.learning_goal,
            payload.english_level,
            str(payload.minutes_per_lesson),
            ",".join(sorted(payload.content_types)),
        ]
    )
    idempotency_key = hashlib.sha256(key_material.encode("utf-8")).hexdigest()[:64]
    existing = await db.scalar(select(AiJob).where(AiJob.idempotency_key == idempotency_key))
    if existing is not None and existing.status in ("queued", "running", "completed"):
        return envelope(JobOut.model_validate(existing).model_dump(), meta={"existing": True})

    job = AiJob(
        user_id=user.id,
        project_id=project.id,
        job_type="generate_course",
        status="queued",
        idempotency_key=idempotency_key,
        input_ref=payload.model_dump(mode="json"),
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)
    await dispatch_job(background_tasks, "generate_course", job.id)
    return envelope(JobOut.model_validate(job).model_dump())


@router.get("")
async def list_plans(
    project_id: uuid.UUID = None,  # type: ignore[assignment]
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    page, size, offset = parse_pagination(page, page_size)
    stmt = select(LearningPlan).where(LearningPlan.user_id == user.id)
    if project_id:
        stmt = stmt.where(LearningPlan.project_id == project_id)
    total = await db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = (await db.execute(stmt.order_by(LearningPlan.created_at.desc()).offset(offset).limit(size))).scalars().all()
    return envelope(
        [PlanOut.model_validate(p).model_dump() for p in rows],
        meta={"page": page, "page_size": size, "total": int(total or 0)},
    )


@router.get("/{plan_id}")
async def get_plan(plan_id: uuid.UUID, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    plan = await _owned_plan(db, user, plan_id)
    out = PlanDetailOut.model_validate(plan).model_dump()
    out["lessons"] = [LessonSummaryOut.model_validate(l).model_dump() for l in plan.lessons]
    return envelope(out)


@router.patch("/{plan_id}")
async def update_plan(
    plan_id: uuid.UUID,
    title: str = "",
    status: str = "",
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    plan = await _owned_plan(db, user, plan_id)
    if title:
        if not (1 <= len(title.strip()) <= 200):
            raise AppError("VALIDATION_ERROR", "标题长度需在 1~200 字之间。", 422)
        plan.title = title.strip()
    if status:
        if status not in ("active", "completed", "archived"):
            raise AppError("VALIDATION_ERROR", "status 不合法。", 422)
        plan.status = status
    await db.commit()
    out = PlanDetailOut.model_validate(plan).model_dump()
    out["lessons"] = [LessonSummaryOut.model_validate(l).model_dump() for l in plan.lessons]
    return envelope(out)


@router.delete("/{plan_id}")
async def delete_plan(plan_id: uuid.UUID, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    plan = await _owned_plan(db, user, plan_id)
    sub_lessons = select(Lesson.id).where(Lesson.learning_plan_id == plan.id)
    sub_exercises = select(Exercise.id).where(Exercise.lesson_id.in_(sub_lessons))
    await db.execute(update(PracticeRecord).where(PracticeRecord.exercise_id.in_(sub_exercises)).values(exercise_id=None))
    await db.execute(sa_delete(Exercise).where(Exercise.lesson_id.in_(sub_lessons)))
    await db.execute(sa_delete(Lesson).where(Lesson.learning_plan_id == plan.id))
    await db.execute(sa_delete(LearningPlanDocument).where(LearningPlanDocument.plan_id == plan.id))
    await db.delete(plan)
    await db.commit()
    return envelope({"deleted": True})
