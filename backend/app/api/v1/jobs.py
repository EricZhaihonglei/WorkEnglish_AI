"""任务路由：查询与重试。"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.errors import AppError, envelope, not_found
from app.db.session import get_db
from app.models import AiJob, User
from app.schemas.common import MAX_JOB_RETRIES, JobOut
from app.services.job_dispatch import dispatch_job

router = APIRouter(prefix="/jobs", tags=["jobs"])

RETRYABLE_JOB_TYPES = {"parse_document", "analyze_project", "generate_course"}


async def _owned_job(db: AsyncSession, user: User, job_id: uuid.UUID) -> AiJob:
    job = await db.get(AiJob, job_id)
    if job is None or job.user_id != user.id:
        raise not_found("任务不存在。")
    return job


@router.get("/{job_id}")
async def get_job(job_id: uuid.UUID, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    job = await _owned_job(db, user, job_id)
    message = {
        "queued": "任务排队中",
        "running": "任务处理中",
        "completed": "任务已完成",
        "failed": job.error_message or "任务失败",
    }.get(job.status, "")
    return envelope(
        {
            "id": str(job.id),
            "job_type": job.job_type,
            "status": job.status,
            "progress": job.progress,
            "message": message,
            "error_code": job.error_code,
            "error_message": job.error_message,
            "result_ref": job.result_ref,
        }
    )


@router.post("/{job_id}/retry", status_code=202)
async def retry_job(
    job_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    job = await _owned_job(db, user, job_id)
    if job.job_type not in RETRYABLE_JOB_TYPES:
        raise AppError("NOT_RETRYABLE", "该任务类型不支持重试。", 409)
    if job.status != "failed":
        raise AppError("NOT_RETRYABLE", "仅失败任务可以重试。", 409)
    if (job.retry_count or 0) >= MAX_JOB_RETRIES:
        raise AppError("RETRY_LIMIT_REACHED", "重试次数已达上限。", 409)
    job.status = "queued"
    job.error_code = None
    job.error_message = None
    job.retry_count = (job.retry_count or 0) + 1
    await db.commit()
    await db.refresh(job)
    await dispatch_job(background_tasks, job.job_type, job.id)
    return envelope(JobOut.model_validate(job).model_dump())
