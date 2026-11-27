"""文档路由：上传/列表/状态/预览/分段（S4）/下载/重试/删除。"""
from __future__ import annotations

import hashlib
import uuid
from typing import Optional
from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, Depends, File, Response, UploadFile
from sqlalchemy import delete as sa_delete
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.errors import AppError, envelope, not_found
from app.db.base import utcnow
from app.db.session import get_db
from app.models import AiJob, Document, DocumentChunk, LearningPlanDocument, Project, User
from app.schemas.common import ALLOWED_UPLOAD_EXTENSIONS, MAX_JOB_RETRIES, JobOut, parse_pagination
from app.schemas.document import ChunkListOut, ChunkOut, DocumentOut, DocumentStatusOut, PreviewOut
from app.services.audit import record_audit
from app.services.job_dispatch import dispatch_job
from app.services.storage import generate_object_key, get_storage

logger = __import__("logging").getLogger(__name__)

router = APIRouter(tags=["documents"])

_MIME_BY_KIND = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "txt": "text/plain",
    "md": "text/markdown",
}


async def _get_owned_document(db: AsyncSession, user: User, document_id: uuid.UUID) -> Document:
    doc = await db.get(Document, document_id)
    if doc is None or doc.user_id != user.id:
        raise not_found("文档不存在。")
    return doc


def _quality_warning(doc: Document, job: Optional[AiJob]) -> Optional[str]:
    if doc.page_count and doc.extracted_char_count is not None:
        if doc.extracted_char_count < max(100, doc.page_count * 20):
            return "解析到的文本过少，可能为扫描件或图片型文件；当前版本暂不支持 OCR，建议上传可复制文本的版本。"
    if job and isinstance(job.result_ref, dict):
        return job.result_ref.get("warning")
    return None


@router.post("/projects/{project_id}/documents", status_code=201)
async def upload_documents(
    project_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    settings = get_settings()
    project = await db.get(Project, project_id)
    if project is None or project.user_id != user.id:
        raise not_found("项目不存在。")
    if len(files) > settings.max_files_per_upload:
        raise AppError("TOO_MANY_FILES", f"单次最多上传 {settings.max_files_per_upload} 个文件。", 400)
    day_start = utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    daily_count = await db.scalar(
        select(func.count()).select_from(Document).where(Document.user_id == user.id, Document.created_at >= day_start)
    )
    if int(daily_count or 0) + len(files) > settings.max_uploads_per_day:
        raise AppError("UPLOAD_LIMIT", "已达今日上传数量上限，请明日再试。", 429)

    created_docs: list[dict] = []
    created_jobs: list[dict] = []
    duplicates: list[str] = []
    for file in files:
        filename = file.filename or "unnamed"
        ext = ("." + filename.rsplit(".", 1)[-1].lower()) if "." in filename else ""
        if ext not in ALLOWED_UPLOAD_EXTENSIONS:
            raise AppError("UNSUPPORTED_TYPE", f"不支持的文件类型：{filename}（支持 {', '.join(ALLOWED_UPLOAD_EXTENSIONS)}）", 400)
        data = await file.read()
        if len(data) == 0:
            raise AppError("EMPTY_FILE", f"文件为空：{filename}", 400)
        if len(data) > settings.max_upload_size_bytes:
            raise AppError("FILE_TOO_LARGE", f"文件超过大小限制（{settings.max_upload_size_mb} MB）：{filename}", 413)
        checksum = hashlib.sha256(data).hexdigest()
        dup = await db.scalar(select(Document).where(Document.project_id == project.id, Document.checksum_sha256 == checksum))
        if dup is not None and dup.status != "deleted":
            duplicates.append(filename)
            continue

        doc_id = uuid.uuid4()
        storage_key = generate_object_key(user.id, doc_id, ext)
        get_storage().save(storage_key, data)

        # 文件签名与扩展名双重检查
        head = data[:8]
        if (ext == ".pdf" and not head.startswith(b"%PDF-")) or (
            ext in (".docx", ".pptx") and not head.startswith(b"PK\x03\x04")
        ):
            get_storage().delete(storage_key)
            raise AppError("FILE_CONTENT_MISMATCH", f"文件内容与扩展名不符：{filename}", 400)

        document = Document(
            id=doc_id,
            user_id=user.id,
            project_id=project.id,
            original_filename=filename[:255],
            storage_key=storage_key,
            mime_type=_MIME_BY_KIND.get(ext[1:], "application/octet-stream"),
            file_extension=ext,
            file_size_bytes=len(data),
            checksum_sha256=checksum,
            status="uploaded",
        )
        db.add(document)
        await db.flush()
        job = AiJob(user_id=user.id, project_id=project.id, document_id=document.id, job_type="parse_document", status="queued")
        db.add(job)
        await db.flush()
        await db.commit()
        await db.refresh(document)
        await db.refresh(job)
        await dispatch_job(background_tasks, "parse_document", job.id)
        created_docs.append(DocumentOut.model_validate(document).model_dump())
        created_jobs.append(JobOut.model_validate(job).model_dump())
    return envelope({"documents": created_docs, "jobs": created_jobs, "duplicates": duplicates})


@router.get("/projects/{project_id}/documents")
async def list_documents(
    project_id: uuid.UUID,
    page: int = 1,
    page_size: int = 50,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    project = await db.get(Project, project_id)
    if project is None or project.user_id != user.id:
        raise not_found("项目不存在。")
    page, size, offset = parse_pagination(page, page_size)
    stmt = select(Document).where(Document.project_id == project_id, Document.user_id == user.id)
    total = await db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = (await db.execute(stmt.order_by(Document.created_at.desc()).offset(offset).limit(size))).scalars().all()
    return envelope(
        [DocumentOut.model_validate(d).model_dump() for d in rows],
        meta={"page": page, "page_size": size, "total": int(total or 0)},
    )


@router.get("/documents/{document_id}")
async def get_document(document_id: uuid.UUID, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    doc = await _get_owned_document(db, user, document_id)
    return envelope(DocumentOut.model_validate(doc).model_dump())


@router.get("/documents/{document_id}/status")
async def get_document_status(document_id: uuid.UUID, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    doc = await _get_owned_document(db, user, document_id)
    job = await db.scalar(
        select(AiJob).where(AiJob.document_id == doc.id, AiJob.job_type == "parse_document").order_by(AiJob.created_at.desc()).limit(1)
    )
    return envelope(
        DocumentStatusOut(
            document_id=doc.id,
            status=doc.status,
            error_code=doc.error_code,
            error_message=doc.error_message,
            job_id=job.id if job else None,
            progress=job.progress if job else 0,
        ).model_dump()
    )


@router.get("/documents/{document_id}/preview")
async def preview_document(document_id: uuid.UUID, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    doc = await _get_owned_document(db, user, document_id)
    job = await db.scalar(
        select(AiJob).where(AiJob.document_id == doc.id, AiJob.job_type == "parse_document").order_by(AiJob.created_at.desc()).limit(1)
    )
    chunks = (
        await db.execute(select(DocumentChunk).where(DocumentChunk.document_id == doc.id).order_by(DocumentChunk.chunk_index).limit(5))
    ).scalars().all()
    return envelope(
        PreviewOut(
            document_id=doc.id,
            page_count=doc.page_count,
            extracted_char_count=doc.extracted_char_count,
            warning=_quality_warning(doc, job),
            chunks_preview=[ChunkOut.model_validate(c) for c in chunks],
        ).model_dump()
    )


@router.get("/documents/{document_id}/chunks")
async def list_chunks(
    document_id: uuid.UUID,
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """V1.1 S4：按分段回看原文（供来源引用跳转）。"""
    doc = await _get_owned_document(db, user, document_id)
    page, size, offset = parse_pagination(page, page_size)
    stmt = select(DocumentChunk).where(DocumentChunk.document_id == doc.id)
    total = await db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = (await db.execute(stmt.order_by(DocumentChunk.chunk_index).offset(offset).limit(size))).scalars().all()
    out = ChunkListOut(items=[ChunkOut.model_validate(c) for c in rows], total=int(total or 0), page=page, page_size=size)
    return envelope(out.model_dump())


@router.get("/documents/{document_id}/download")
async def download_document(document_id: uuid.UUID, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)) -> Response:
    doc = await _get_owned_document(db, user, document_id)
    try:
        data = get_storage().open(doc.storage_key)
    except FileNotFoundError:
        raise not_found("原始文件不存在或已被清理。")
    filename = quote(doc.original_filename)
    return Response(
        content=data,
        media_type=doc.mime_type or "application/octet-stream",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
    )


@router.post("/documents/{document_id}/retry", status_code=202)
async def retry_document(
    document_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    doc = await _get_owned_document(db, user, document_id)
    job = await db.scalar(
        select(AiJob).where(AiJob.document_id == doc.id, AiJob.job_type == "parse_document").order_by(AiJob.created_at.desc()).limit(1)
    )
    if doc.status not in ("failed",) or job is None:
        raise AppError("NOT_RETRYABLE", "仅处理失败的文档可以重试。", 409)
    if (job.retry_count or 0) >= MAX_JOB_RETRIES:
        raise AppError("RETRY_LIMIT_REACHED", "重试次数已达上限，请重新上传文件。", 409)
    doc.status = "queued"
    doc.error_code = None
    doc.error_message = None
    job.status = "queued"
    job.error_code = None
    job.error_message = None
    job.retry_count = (job.retry_count or 0) + 1
    await db.commit()
    await db.refresh(job)
    await dispatch_job(background_tasks, "parse_document", job.id)
    return envelope(JobOut.model_validate(job).model_dump())


@router.delete("/documents/{document_id}")
async def delete_document(
    document_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    doc = await _get_owned_document(db, user, document_id)
    storage_key = doc.storage_key
    await db.execute(sa_delete(DocumentChunk).where(DocumentChunk.document_id == doc.id))
    await db.execute(sa_delete(LearningPlanDocument).where(LearningPlanDocument.document_id == doc.id))
    await db.execute(sa_delete(AiJob).where(AiJob.document_id == doc.id))
    await db.delete(doc)
    await db.commit()

    def _cleanup() -> None:
        try:
            get_storage().delete(storage_key)
        except Exception:
            logger.warning("删除存储对象失败 key=%s", storage_key, exc_info=True)

    background_tasks.add_task(_cleanup)
    await record_audit(db, "document_deleted", user_id=user.id, detail={"document_id": str(document_id)})
    return envelope({"deleted": True, "note": "课程中引用该文档的历史来源将标记为来源失效。"})
