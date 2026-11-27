"""练习路由：客观题规则评分 / 主观题 AI 评价 / 记录查询 / 项目介绍任务。"""
from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.errors import AppError, envelope, not_found
from app.db.session import get_db
from app.models import Exercise, LearningPlan, Lesson, PracticeRecord, Project, User
from app.schemas.common import parse_pagination
from app.schemas.learning import ExerciseOut, ProjectPitchIn, RecordOut, SubmitIn
from app.services.ai_orchestration import evaluate_exercise_answer
from app.services.citation import normalize_for_match

router = APIRouter(tags=["practice"])

OBJECTIVE_TYPES = {"choice", "fill"}


def grade_objective(exercise: Exercise, payload: SubmitIn) -> Optional[bool]:
    """客观题规则评分；主观题返回 None 交由 AI 评分。"""
    if exercise.exercise_type == "choice":
        selected: object = None
        if payload.answer_json and "selected" in payload.answer_json:
            selected = payload.answer_json.get("selected")
        elif payload.answer_text:
            raw = str(payload.answer_text).strip()
            try:
                selected = int(raw)
            except ValueError:
                selected = raw
        correct = (exercise.content_json or {}).get("correct_index")
        return selected == correct
    if exercise.exercise_type == "fill":
        answer = (payload.answer_text or "").strip()
        accepted = (exercise.content_json or {}).get("accepted_answers") or []
        ans_n = normalize_for_match(answer)
        if not ans_n:
            return False
        for acc in accepted:
            acc_n = normalize_for_match(str(acc))
            if ans_n == acc_n or (len(ans_n) >= 4 and ans_n in acc_n):
                return True
        return False
    return None


async def _get_plan_project(db: AsyncSession, lesson_id: Optional[uuid.UUID]) -> Optional[Project]:
    if lesson_id is None:
        return None
    row = (
        await db.execute(
            select(Project)
            .join(LearningPlan, LearningPlan.project_id == Project.id)
            .join(Lesson, Lesson.learning_plan_id == LearningPlan.id)
            .where(Lesson.id == lesson_id)
        )
    ).scalar()
    return row


@router.post("/exercises/{exercise_id}/submit", status_code=201)
async def submit_exercise(
    exercise_id: uuid.UUID,
    payload: SubmitIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    exercise = await db.get(Exercise, exercise_id)
    if exercise is None or exercise.user_id != user.id:
        raise not_found("练习不存在。")
    if not payload.answer_text and not payload.answer_json:
        raise AppError("VALIDATION_ERROR", "请填写答案后再提交。", 422)

    project = await _get_plan_project(db, exercise.lesson_id)
    record = PracticeRecord(
        user_id=user.id,
        exercise_id=exercise.id,
        answer_text=payload.answer_text or "",
        answer_json=payload.answer_json,
        duration_seconds=payload.duration_seconds,
    )
    if exercise.exercise_type in OBJECTIVE_TYPES:
        record.response_correct = grade_objective(exercise, payload)
        record.score_json = {"rule_based": True, "correct": record.response_correct}
        record.model_name = "rule_based"
        record.prompt_version = "objective_v1"
        record.feedback_json = {"overall_summary_zh": "回答正确。" if record.response_correct else "回答不正确，请参考题目解析。"}
    else:
        if not (payload.answer_text or "").strip():
            raise AppError("VALIDATION_ERROR", "该题型需要文字作答。", 422)
        result = await evaluate_exercise_answer(
            db,
            user_id=user.id,
            project=project,
            exercise_type=exercise.exercise_type,
            exercise_prompt=exercise.prompt,
            rubric=exercise.rubric_json,
            answer_text=payload.answer_text,
        )
        record.score_json = result["score_json"]
        record.feedback_json = result["feedback_json"]
        record.model_name = result["model_name"]
        record.prompt_version = result["prompt_version"]
        record.response_correct = None
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return envelope(RecordOut.model_validate(record).model_dump())


@router.get("/practice/records")
async def list_records(
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    page, size, offset = parse_pagination(page, page_size)
    stmt = (
        select(PracticeRecord, Exercise.exercise_type)
        .join(Exercise, PracticeRecord.exercise_id == Exercise.id, isouter=True)
        .where(PracticeRecord.user_id == user.id)
    )
    total = await db.scalar(select(func.count()).select_from(PracticeRecord).where(PracticeRecord.user_id == user.id))
    rows = (await db.execute(stmt.order_by(PracticeRecord.submitted_at.desc()).offset(offset).limit(size))).all()
    items = []
    for rec, ex_type in rows:
        item = RecordOut.model_validate(rec).model_dump()
        item["exercise_type"] = ex_type
        items.append(item)
    return envelope(items, meta={"page": page, "page_size": size, "total": int(total or 0)})


@router.get("/practice/records/{record_id}")
async def get_record(record_id: uuid.UUID, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    rec = await db.get(PracticeRecord, record_id)
    if rec is None or rec.user_id != user.id:
        raise not_found("练习记录不存在。")
    return envelope(RecordOut.model_validate(rec).model_dump())


@router.post("/practice/project-pitch", status_code=201)
async def create_project_pitch(
    payload: ProjectPitchIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    project = await db.get(Project, payload.project_id)
    if project is None or project.user_id != user.id:
        raise not_found("项目不存在。")
    exercise = Exercise(
        user_id=user.id,
        lesson_id=None,
        exercise_type="project_pitch",
        prompt=f"用 3-5 句英文介绍项目「{project.name}」的背景、技术方案与你的贡献。",
        content_json={"project_id": str(project.id), "min_sentences": 3, "max_sentences": 5},
        rubric_json={"key_points": ["background", "tech approach", "contribution"]},
        order_index=0,
    )
    db.add(exercise)
    await db.commit()
    await db.refresh(exercise)
    return envelope(ExerciseOut.model_validate(exercise).model_dump())
