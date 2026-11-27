"""项目路由：CRUD + AI 项目理解触发 + 摘要编辑（D4 乐观锁）。"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy import delete as sa_delete
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.errors import AppError, envelope, not_found
from app.db.base import utcnow
from app.db.session import get_db
from app.models import (
    AiJob,
    Document,
    DocumentChunk,
    Exercise,
    LearningPlan,
    LearningPlanDocument,
    Lesson,
    PracticeRecord,
    Project,
    User,
)
from app.schemas.common import JobOut, parse_pagination
from app.schemas.project import AiSummaryPatchIn, ProjectCreateIn, ProjectDetailOut, ProjectOut, ProjectUpdateIn
from app.services.audit import record_audit
from app.services.job_dispatch import dispatch_job

logger = __import__("logging").getLogger(__name__)

router = APIRouter(prefix="/projects", tags=["projects"])


def _project_out(p: Project, with_summary: bool = False) -> dict:
    base = ProjectOut.model_validate(p).model_dump()
    base["has_ai_summary"] = bool(p.ai_summary)
    if with_summary:
        return ProjectDetailOut(**{**base, "ai_summary": p.ai_summary}).model_dump()
    return base


async def _owned_project(db: AsyncSession, user: User, project_id: uuid.UUID) -> Project:
    project = await db.get(Project, project_id)
    if project is None or project.user_id != user.id:
        raise not_found("项目不存在。")
    return project


@router.get("")
async def list_projects(
    page: int = 1,
    page_size: int = 20,
    status: str = "",
    q: str = "",
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    page, size, offset = parse_pagination(page, page_size)
    stmt = select(Project).where(Project.user_id == user.id)
    if status:
        stmt = stmt.where(Project.status == status)
    if q:
        stmt = stmt.where(Project.name.ilike(f"%{q}%"))
    total = await db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = (await db.execute(stmt.order_by(Project.updated_at.desc()).offset(offset).limit(size))).scalars().all()
    return envelope([_project_out(p) for p in rows], meta={"page": page, "page_size": size, "total": int(total or 0)})


@router.post("", status_code=201)
async def create_project(
    payload: ProjectCreateIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    project = Project(user_id=user.id, **payload.model_dump())
    db.add(project)
    await db.commit()
    await db.refresh(project)
    return envelope(_project_out(project), meta={"project_id": str(project.id)})


@router.get("/{project_id}")
async def get_project(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    project = await _owned_project(db, user, project_id)
    doc_count = await db.scalar(select(func.count()).select_from(Document).where(Document.project_id == project.id))
    lesson_count = await db.scalar(
        select(func.count())
        .select_from(Lesson)
        .join(LearningPlan, Lesson.learning_plan_id == LearningPlan.id)
        .where(LearningPlan.project_id == project.id)
    )
    out = _project_out(project, with_summary=True)
    out["document_count"] = int(doc_count or 0)
    out["lesson_count"] = int(lesson_count or 0)
    return envelope(out)


@router.patch("/{project_id}")
async def update_project(
    project_id: uuid.UUID,
    payload: ProjectUpdateIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    project = await _owned_project(db, user, project_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(project, field, value)
    await db.commit()
    await db.refresh(project)
    return envelope(_project_out(project))


@router.delete("/{project_id}")
async def delete_project(
    project_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    project = await _owned_project(db, user, project_id)

    sub_plans = select(LearningPlan.id).where(LearningPlan.project_id == project.id)
    sub_lessons = select(Lesson.id).where(Lesson.learning_plan_id.in_(sub_plans))
    sub_exercises = select(Exercise.id).where(Exercise.lesson_id.in_(sub_lessons))
    sub_docs = select(Document.id).where(Document.project_id == project.id)

    doc_rows = (await db.execute(select(Document).where(Document.project_id == project.id))).scalars().all()
    storage_keys = [d.storage_key for d in doc_rows]

    await db.execute(sa_delete(PracticeRecord).where(PracticeRecord.exercise_id.in_(sub_exercises)))
    await db.execute(sa_delete(Exercise).where(Exercise.lesson_id.in_(sub_lessons)))
    await db.execute(sa_delete(Lesson).where(Lesson.learning_plan_id.in_(sub_plans)))
    await db.execute(sa_delete(LearningPlanDocument).where(LearningPlanDocument.plan_id.in_(sub_plans)))
    await db.execute(sa_delete(LearningPlan).where(LearningPlan.id.in_(sub_plans)))
    await db.execute(sa_delete(DocumentChunk).where(DocumentChunk.document_id.in_(sub_docs)))
    await db.execute(sa_delete(Document).where(Document.project_id == project.id))
    await db.execute(sa_delete(AiJob).where(AiJob.project_id == project.id))
    await db.delete(project)
    await db.commit()

    def _cleanup_storage() -> None:
        from app.services.storage import get_storage

        for key in storage_keys:
            try:
                get_storage().delete(key)
            except Exception:
                logger.warning("删除存储对象失败 key=%s", key, exc_info=True)

    background_tasks.add_task(_cleanup_storage)
    await record_audit(db, "project_deleted", user_id=user.id, detail={"project_id": str(project.id)})
    return envelope({"deleted": True})


@router.post("/{project_id}/analyze", status_code=202)
async def analyze_project(
    project_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    project = await _owned_project(db, user, project_id)
    docs_completed = await db.scalar(
        select(func.count()).select_from(Document).where(Document.project_id == project.id, Document.status == "completed")
    )
    if int(docs_completed or 0) == 0:
        raise AppError("NO_DOCUMENT_TEXT", "请先上传文档并等待解析完成，再触发项目理解。", 409)
    existing = await db.scalar(
        select(AiJob).where(
            AiJob.project_id == project.id,
            AiJob.job_type == "analyze_project",
            AiJob.status.in_(["queued", "running"]),
        )
    )
    if existing is not None:
        return envelope(JobOut.model_validate(existing).model_dump(), meta={"existing": True})
    job = AiJob(user_id=user.id, project_id=project.id, job_type="analyze_project", status="queued")
    db.add(job)
    await db.commit()
    await db.refresh(job)
    await dispatch_job(background_tasks, "analyze_project", job.id)
    return envelope(JobOut.model_validate(job).model_dump())


@router.patch("/{project_id}/ai-summary")
async def patch_ai_summary(
    project_id: uuid.UUID,
    payload: AiSummaryPatchIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """用户编辑 AI 项目摘要；expected_version 不匹配返回 409（D4 乐观锁）。"""
    project = await _owned_project(db, user, project_id)
    if not project.ai_summary or (project.ai_summary_version or 0) == 0:
        raise AppError("NO_AI_SUMMARY", "尚无 AI 项目摘要，请先触发项目理解。", 409)
    if project.ai_summary_version != payload.expected_version:
        raise AppError("SUMMARY_VERSION_CONFLICT", "摘要已被其他修改更新，请刷新后重试。", 409)
    summary = dict(project.ai_summary)
    summary["data"] = payload.ai_summary
    summary["edited_by"] = "user"
    summary["edited_at"] = utcnow().isoformat()
    project.ai_summary = summary
    project.ai_summary_version += 1
    await db.commit()
    return envelope({"ai_summary_version": project.ai_summary_version})
