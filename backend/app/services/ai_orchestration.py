"""AI 编排：文档解析、项目理解（Map-Reduce）、课程生成（逐课）、答案评价。

落实 V1.1：S2（Map-Reduce + 逐课生成/独立重试）、S3（引用内容匹配）、D1（关联表）、D3（幂等）、S7（预算检查）。
"""
from __future__ import annotations

import json
import logging
import uuid as uuidlib
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy import delete as sa_delete
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.gateway import ensure_daily_budget, get_gateway
from app.ai.schemas import (
    AnalysisBatchOut,
    EvaluationOut,
    LessonGenerationOut,
    PlanOutlineOut,
    ProjectAnalysisOut,
)
from app.core.config import get_settings
from app.core.errors import AppError
from app.db.base import utcnow
from app.db.session import get_session_factory
from app.models import (
    AiJob,
    Document,
    DocumentChunk,
    Exercise,
    LearningPlan,
    LearningPlanDocument,
    Lesson,
    Project,
)
from app.services.citation import verify_evidence_items
from app.services.parsing import PARSER_VERSION, build_chunks, detect_extension_kind, extract_blocks
from app.services.storage import get_storage

logger = logging.getLogger(__name__)

PROMPT_DIR = Path(__file__).resolve().parents[1] / "ai" / "prompts"


@lru_cache(maxsize=None)
def _load_prompt(filename: str) -> str:
    return (PROMPT_DIR / filename).read_text(encoding="utf-8")


def _compact_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def _meta_line(meta: Dict[str, Any]) -> str:
    return "[META] " + _compact_json(meta)


def _chunk_sources(chunks: List[DocumentChunk]) -> List[Dict[str, Any]]:
    return [
        {
            "document_id": str(c.document_id),
            "source_type": c.source_type,
            "source_locator": c.source_locator,
            "content": c.content,
        }
        for c in chunks
    ]


def _sources_block(sources: List[Dict[str, Any]], limit: Optional[int] = None) -> str:
    lines = ["[SOURCES]"]
    for s in (sources[:limit] if limit else sources):
        lines.append(
            _compact_json(
                {
                    "document_id": s["document_id"],
                    "source_type": s["source_type"],
                    "locator": s["source_locator"],
                    "snippet": s["content"][:200],
                }
            )
        )
    return "\n".join(lines)


def _chunks_by_document(chunks: List[DocumentChunk]) -> Dict[str, List[str]]:
    out: Dict[str, List[str]] = {}
    for c in chunks:
        out.setdefault(str(c.document_id), []).append(c.content)
    return out


def _make_batches(chunks: List[DocumentChunk], max_chars: int) -> List[str]:
    batches: List[List[str]] = []
    cur: List[str] = []
    cur_len = 0
    for c in chunks:
        piece = c.content if len(c.content) <= max_chars else c.content[:max_chars]
        if cur_len + len(piece) + 2 > max_chars and cur:
            batches.append(cur)
            cur, cur_len = [], 0
        cur.append(piece)
        cur_len += len(piece) + 2
    if cur:
        batches.append(cur)
    return ["\n\n".join(b) for b in batches] if batches else ["（无文本）"]


def _dedupe(items: List[Any], limit: int) -> List[str]:
    return list(dict.fromkeys([str(i).strip() for i in items if str(i).strip()]))[:limit]


def _collect_evidence(data: Dict[str, Any]) -> List[Dict[str, Any]]:
    evs: List[Dict[str, Any]] = []
    for key in ("technologies", "topics", "tasks", "challenges", "solutions", "outcomes"):
        for item in data.get(key) or []:
            for ev in item.get("evidence") or []:
                evs.append(ev)
    return evs


# ---------- 任务控制 ----------
async def _load_job(session: AsyncSession, job_id: Any) -> AiJob:
    job = await session.get(AiJob, uuidlib.UUID(str(job_id)))
    if job is None:
        raise AppError("NOT_FOUND", "任务不存在。", 404)
    return job


async def _set_progress(session: AsyncSession, job: AiJob, value: int) -> None:
    job.progress = max(job.progress or 0, int(value))
    await session.commit()


async def _job_fail(session: AsyncSession, job: AiJob, code: str, message: str) -> None:
    job.status = "failed"
    job.error_code = code
    job.error_message = message
    job.finished_at = utcnow()
    await session.commit()


async def _job_complete(session: AsyncSession, job: AiJob, result: Dict[str, Any]) -> None:
    job.status = "completed"
    job.progress = 100
    job.result_ref = result
    job.finished_at = utcnow()
    await session.commit()


# ---------- 文档解析 ----------
async def execute_parse_document(job_id: str) -> None:
    factory = get_session_factory()
    async with factory() as session:
        job = await _load_job(session, job_id)
        doc = await session.get(Document, job.document_id) if job.document_id else None
        if doc is None:
            await _job_fail(session, job, "DOCUMENT_MISSING", "文档不存在或已被删除。")
            return
        try:
            job.status = "running"
            job.started_at = utcnow()
            doc.status = "processing"
            doc.error_code = None
            doc.error_message = None
            await session.commit()

            data = get_storage().open(doc.storage_key)
            kind = detect_extension_kind(doc.file_extension, data[:8])
            if kind is None:
                raise AppError("UNSUPPORTED_FILE", "文件内容与声明类型不符或格式不支持。", 400)
            blocks, meta = extract_blocks(data, kind)
            await _set_progress(session, job, 50)

            chunk_dicts = build_chunks(blocks)
            await session.execute(sa_delete(DocumentChunk).where(DocumentChunk.document_id == doc.id))
            for i, c in enumerate(chunk_dicts):
                session.add(
                    DocumentChunk(
                        user_id=doc.user_id,
                        document_id=doc.id,
                        project_id=doc.project_id,
                        chunk_index=i,
                        content=c["content"],
                        normalized_content=c["normalized_content"],
                        source_type=c["source_type"],
                        source_locator=c["source_locator"],
                        heading_path=c["heading_path"],
                        char_start=c["char_start"],
                        char_end=c["char_end"],
                        content_hash=c["content_hash"],
                    )
                )
            doc.page_count = meta.get("page_count")
            doc.extracted_char_count = sum(len(c["content"]) for c in chunk_dicts)
            doc.parser_version = PARSER_VERSION
            doc.status = "completed"
            doc.processed_at = utcnow()
            await _job_complete(session, job, {"chunk_count": len(chunk_dicts), "warning": meta.get("warning")})
        except AppError as exc:
            doc.status = "failed"
            doc.error_code = exc.code
            doc.error_message = exc.message
            await session.commit()
            await _job_fail(session, job, exc.code, exc.message)
        except Exception:
            logger.exception("解析任务失败 job=%s", job_id)
            doc.status = "failed"
            doc.error_code = "PARSER_FAILED"
            doc.error_message = "文档解析失败，请尝试重新上传。"
            await session.commit()
            await _job_fail(session, job, "PARSER_FAILED", "文档解析失败，请尝试重新上传。")


# ---------- 项目理解（Map-Reduce，V1.1 S2） ----------
async def execute_analyze_project(job_id: str) -> None:
    settings = get_settings()
    factory = get_session_factory()
    async with factory() as session:
        job = await _load_job(session, job_id)
        project = await session.get(Project, job.project_id) if job.project_id else None
        if project is None:
            await _job_fail(session, job, "PROJECT_MISSING", "项目不存在或已被删除。")
            return
        try:
            await ensure_daily_budget(session, project.user_id)

            chunks = (
                await session.execute(
                    select(DocumentChunk)
                    .where(DocumentChunk.project_id == project.id)
                    .order_by(DocumentChunk.document_id, DocumentChunk.chunk_index)
                )
            ).scalars().all()
            if not chunks:
                raise AppError("NO_DOCUMENT_TEXT", "没有可分析的文档文本，请先上传并完成解析。", 409)

            job.status = "running"
            job.started_at = utcnow()
            await session.commit()

            sources = _chunk_sources(chunks)
            batches = _make_batches(chunks, settings.llm_max_input_chars)
            gateway = get_gateway()
            all_topics: List[str] = []
            all_terms: List[str] = []
            all_facts: List[str] = []
            for i, batch_text in enumerate(batches):
                user_prompt = (
                    _meta_line({"project_name": project.name, "domain": project.domain, "batch": i + 1, "total_batches": len(batches)})
                    + "\n"
                    + _sources_block(_sources_subset(sources, batch_text))
                    + "\n\n[TEXT]\n"
                    + batch_text
                )
                out: AnalysisBatchOut = await gateway.generate(
                    operation="project_analysis_batch",
                    prompt_version="project_analysis_batch_v1",
                    system_prompt=_load_prompt("project_analysis_batch_v1.md"),
                    user_prompt=user_prompt,
                    schema=AnalysisBatchOut,
                    session_factory=factory,
                    user_id=project.user_id,
                    task_id=job.id,
                )
                all_topics.extend(t.name for t in out.topics)
                all_terms.extend(out.candidate_terms)
                all_facts.extend(out.facts)
                await _set_progress(session, job, int(10 + 60 * (i + 1) / len(batches)))

            digest = {
                "topics": _dedupe(all_topics, 12),
                "candidate_terms": _dedupe(all_terms, 40),
                "facts": _dedupe(all_facts, 20),
            }
            final_prompt = (
                _meta_line({"project_name": project.name, "domain": project.domain})
                + "\n"
                + _sources_block(sources, limit=30)
                + "\n\n[DIGEST] "
                + _compact_json(digest)
            )
            analysis: ProjectAnalysisOut = await gateway.generate(
                operation="project_analysis",
                prompt_version="project_analysis_v1",
                system_prompt=_load_prompt("project_analysis_v1.md"),
                user_prompt=final_prompt,
                schema=ProjectAnalysisOut,
                session_factory=factory,
                user_id=project.user_id,
                task_id=job.id,
                retry_on_output_error=1,
            )
            await _set_progress(session, job, 90)

            data = analysis.model_dump()
            # S3：引用内容匹配校验（归属校验由 chunks_by_document 的范围天然保证）
            evidence = _collect_evidence(data)
            verify_evidence_items(evidence, _chunks_by_document(chunks))
            verified = sum(1 for ev in evidence if ev.get("verified"))
            unverified = len(evidence) - verified

            summary = {
                "schema": "workenglish.project_analysis.v1",
                "generated_by": gateway.model,
                "generated_at": utcnow().isoformat(),
                "citation_stats": {"total": len(evidence), "verified": verified, "unverified": unverified},
                "data": data,
            }
            project.ai_summary = summary
            project.ai_summary_version = (project.ai_summary_version or 0) + 1
            await _job_complete(
                session,
                job,
                {"summary_version": project.ai_summary_version, "verified_citations": verified, "unverified_citations": unverified},
            )
        except AppError as exc:
            await _job_fail(session, job, exc.code, exc.message)
        except Exception:
            logger.exception("项目理解任务失败 job=%s", job_id)
            await _job_fail(session, job, "ANALYZE_FAILED", "项目理解任务失败，请稍后重试。")


def _sources_subset(sources: List[Dict[str, Any]], batch_text: str) -> List[Dict[str, Any]]:
    """从 batch 文本匹配对应来源（按 snippet 前缀匹配，供分批 evidence 引用）。"""
    out: List[Dict[str, Any]] = []
    for s in sources:
        snippet = s["content"][:200]
        if snippet and snippet[:80] in batch_text:
            out.append(s)
        if len(out) >= 20:
            break
    return out or sources[:20]


# ---------- 课程生成（逐课生成，V1.1 S2；失败不保存半成品） ----------
async def execute_generate_course(job_id: str) -> None:
    factory = get_session_factory()
    async with factory() as session:
        job = await _load_job(session, job_id)
        config: Dict[str, Any] = dict(job.input_ref or {})
        try:
            project = await session.get(Project, uuidlib.UUID(str(config.get("project_id")))) if config.get("project_id") else None
            if project is None or project.user_id != job.user_id:
                raise AppError("PROJECT_MISSING", "项目不存在或已被删除。", 404)

            doc_ids = [uuidlib.UUID(str(d)) for d in config.get("document_ids") or []]
            docs = (
                await session.execute(
                    select(Document).where(
                        Document.id.in_(doc_ids),
                        Document.user_id == job.user_id,
                        Document.project_id == project.id,
                        Document.status == "completed",
                    )
                )
            ).scalars().all()
            if len(docs) != len(set(doc_ids)):
                raise AppError("DOCUMENT_NOT_READY", "所选文档尚未完成解析或不存在。", 409)

            await ensure_daily_budget(session, job.user_id)

            chunks = (
                await session.execute(
                    select(DocumentChunk)
                    .where(DocumentChunk.project_id == project.id, DocumentChunk.document_id.in_([d.id for d in docs]))
                    .order_by(DocumentChunk.document_id, DocumentChunk.chunk_index)
                )
            ).scalars().all()
            if not chunks:
                raise AppError("NO_DOCUMENT_TEXT", "所选文档没有可用的解析文本。", 409)

            job.status = "running"
            job.started_at = utcnow()
            await session.commit()

            gateway = get_gateway()
            sources = _chunk_sources(chunks)
            meta = {
                "project_name": project.name,
                "domain": project.domain,
                "learning_goal": config.get("learning_goal"),
                "english_level": config.get("english_level"),
                "minutes_per_lesson": config.get("minutes_per_lesson") or 12,
            }
            summary = (project.ai_summary or {}).get("data") or {}
            prior_terms = _dedupe(
                [t.get("name") for t in summary.get("technologies", [])] + [t.get("name") for t in summary.get("topics", [])],
                12,
            )
            outline_prompt = (
                _meta_line(meta)
                + "\n[TERMS]\n"
                + "\n".join(f"- {t}" for t in prior_terms)
                + "\n"
                + _sources_block(sources, limit=25)
            )
            outline: PlanOutlineOut = await gateway.generate(
                operation="course_outline",
                prompt_version="course_outline_v1",
                system_prompt=_load_prompt("course_outline_v1.md"),
                user_prompt=outline_prompt,
                schema=PlanOutlineOut,
                session_factory=factory,
                user_id=job.user_id,
                task_id=job.id,
                retry_on_output_error=1,
            )
            await _set_progress(session, job, 15)

            lessons_data: List[LessonGenerationOut] = []
            n = len(outline.lessons)
            for i, ls in enumerate(outline.lessons):
                lesson_meta = dict(meta)
                lesson_meta.update({"lesson_title": ls.title, "lesson_objective": ls.objective})
                lesson_prompt = (
                    _meta_line(lesson_meta)
                    + "\n[TERMS]\n"
                    + "\n".join(f"- {t}" for t in (ls.focus_terms or prior_terms[:4]))
                    + "\n[CONTEXT] "
                    + _compact_json(
                        {"summary_zh": summary.get("project_summary_zh", ""), "summary_en": summary.get("project_summary_en", "")}
                    )
                    + "\n"
                    + _sources_block(sources, limit=15)
                )
                lesson = await gateway.generate(
                    operation="lesson_generation",
                    prompt_version="lesson_generation_v1",
                    system_prompt=_load_prompt("lesson_generation_v1.md"),
                    user_prompt=lesson_prompt,
                    schema=LessonGenerationOut,
                    session_factory=factory,
                    user_id=job.user_id,
                    task_id=job.id,
                    retry_on_output_error=2,
                )
                lessons_data.append(lesson)
                await _set_progress(session, job, int(20 + 70 * (i + 1) / n))

            # 全部课程生成成功才落库（不保存残缺课程）
            plan = LearningPlan(
                user_id=job.user_id,
                project_id=project.id,
                title=outline.title[:200],
                learning_goal=config.get("learning_goal") or "project_presentation",
                english_level=config.get("english_level") or "intermediate",
                estimated_minutes=sum(l.estimated_minutes for l in lessons_data) or outline.estimated_minutes,
                generation_config=config,
                status="active",
            )
            session.add(plan)
            await session.flush()
            for d in docs:  # D1：计划-文档关联表
                session.add(LearningPlanDocument(plan_id=plan.id, document_id=d.id))

            for idx, ls in enumerate(lessons_data, start=1):
                content = {
                    "vocabulary": [v.model_dump() for v in ls.vocabulary],
                    "expressions": [e.model_dump() for e in ls.expressions],
                    "grammar_notes": [g.model_dump() for g in ls.grammar_notes],
                    "examples": [e.model_dump() for e in ls.examples],
                    "reading": ls.reading,
                    "output_task": ls.output_task.model_dump() if ls.output_task else None,
                }
                lesson_row = Lesson(
                    user_id=job.user_id,
                    learning_plan_id=plan.id,
                    title=ls.title[:200],
                    order_index=idx,
                    objective=ls.objective,
                    estimated_minutes=ls.estimated_minutes,
                    content_json=content,
                    source_references=[ev.model_dump() for ev in ls.source_references],
                    status="not_started",
                )
                session.add(lesson_row)
                await session.flush()
                for k, ex in enumerate(ls.exercises):
                    session.add(
                        Exercise(
                            user_id=job.user_id,
                            lesson_id=lesson_row.id,
                            exercise_type=ex.exercise_type,
                            prompt=ex.prompt,
                            content_json=ex.content,
                            rubric_json=ex.rubric,
                            order_index=k,
                        )
                    )
                if ls.output_task:
                    session.add(
                        Exercise(
                            user_id=job.user_id,
                            lesson_id=lesson_row.id,
                            exercise_type="project_pitch",
                            prompt=ls.output_task.instruction_zh or ls.output_task.title,
                            content_json={
                                "title": ls.output_task.title,
                                "min_sentences": ls.output_task.min_sentences,
                                "max_sentences": ls.output_task.max_sentences,
                            },
                            rubric_json={},
                            order_index=len(ls.exercises),
                        )
                    )
            await session.commit()
            await _job_complete(session, job, {"plan_id": str(plan.id), "lesson_count": len(lessons_data)})
        except AppError as exc:
            await session.rollback()
            await _job_fail(session, job, exc.code, exc.message)
        except Exception:
            logger.exception("课程生成任务失败 job=%s", job_id)
            await session.rollback()
            await _job_fail(session, job, "COURSE_GENERATION_FAILED", "课程生成失败，请稍后重试。")


# ---------- 答案评价（同步调用，供练习提交使用） ----------
async def evaluate_exercise_answer(
    session: AsyncSession,
    *,
    user_id: uuidlib.UUID,
    project: Optional[Project],
    exercise_type: str,
    exercise_prompt: str,
    rubric: Optional[Dict[str, Any]],
    answer_text: str,
) -> Dict[str, Any]:
    """调用 AI 评价，返回 {score_json, feedback_json, model_name, prompt_version}。"""
    await ensure_daily_budget(session, user_id)
    gateway = get_gateway()
    facts: Dict[str, Any] = {}
    if project and project.ai_summary:
        data = (project.ai_summary or {}).get("data") or {}
        facts = {
            "project_name": data.get("project_title") or project.name,
            "summary_zh": data.get("project_summary_zh", ""),
            "summary_en": data.get("project_summary_en", ""),
            "known_terms": _dedupe(
                [t.get("name") for t in data.get("technologies", [])] + [t.get("name") for t in data.get("topics", [])],
                10,
            ),
        }
    prompt = (
        _meta_line(
            {
                "project_name": project.name if project else "",
                "exercise_type": exercise_type,
                "answer": answer_text[:2000],
            }
        )
        + "\n[PROJECT_FACTS] "
        + _compact_json(facts)
        + "\n[RUBRIC] "
        + _compact_json(rubric or {})
        + "\n[QUESTION]\n"
        + exercise_prompt
        + "\n\n[ANSWER]\n"
        + answer_text
    )
    result: EvaluationOut = await gateway.generate(
        operation="answer_evaluation",
        prompt_version="answer_evaluation_v1",
        system_prompt=_load_prompt("answer_evaluation_v1.md"),
        user_prompt=prompt,
        schema=EvaluationOut,
        session_factory=get_session_factory(),
        user_id=user_id,
        retry_on_output_error=1,
    )
    return {
        "score_json": {k: {"score": d.score, "status": d.status} for k, d in result.dimensions.items()},
        "feedback_json": result.model_dump(),
        "model_name": gateway.model,
        "prompt_version": "answer_evaluation_v1",
    }
