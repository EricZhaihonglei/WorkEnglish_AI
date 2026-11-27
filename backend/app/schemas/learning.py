"""学习计划 / 课程 / 练习 Schema。"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import ALLOWED_CONTENT_TYPES, ENGLISH_LEVELS, LEARNING_GOALS


class GeneratePlanIn(BaseModel):
    project_id: uuid.UUID
    document_ids: list[uuid.UUID] = Field(min_length=1, max_length=10)
    learning_goal: str
    english_level: str
    minutes_per_lesson: int = Field(12, ge=5, le=60)
    content_types: list[str] = Field(
        default_factory=lambda: ["vocabulary", "expressions", "grammar", "reading", "writing"]
    )

    @field_validator("learning_goal")
    @classmethod
    def _v_goal(cls, v: str) -> str:
        if v not in LEARNING_GOALS:
            raise ValueError(f"learning_goal 必须是 {LEARNING_GOALS} 之一")
        return v

    @field_validator("english_level")
    @classmethod
    def _v_level(cls, v: str) -> str:
        if v not in ENGLISH_LEVELS:
            raise ValueError(f"english_level 必须是 {ENGLISH_LEVELS} 之一")
        return v

    @field_validator("content_types")
    @classmethod
    def _v_types(cls, v: list[str]) -> list[str]:
        cleaned = [t for t in v if t in ALLOWED_CONTENT_TYPES]
        if not cleaned:
            raise ValueError(f"content_types 至少包含 {ALLOWED_CONTENT_TYPES} 之一")
        return list(dict.fromkeys(cleaned))


class LessonSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    order_index: int
    estimated_minutes: int
    status: str


class PlanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    title: str
    learning_goal: str
    english_level: str
    estimated_minutes: int
    status: str
    created_at: datetime


class PlanDetailOut(PlanOut):
    generation_config: Optional[dict] = None
    lessons: list[LessonSummaryOut] = []


class LessonPatchIn(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    objective: Optional[str] = Field(None, max_length=2000)
    content_json: Optional[dict] = None


class LessonOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    learning_plan_id: uuid.UUID
    title: str
    order_index: int
    objective: str
    estimated_minutes: int
    status: str
    content_json: Optional[dict] = None
    source_references: list = []
    exercises: list["ExerciseOut"] = []


class ExerciseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    lesson_id: Optional[uuid.UUID] = None
    exercise_type: str
    prompt: str
    content_json: Optional[dict] = None
    rubric_json: Optional[dict] = None
    order_index: int = 0


class SubmitIn(BaseModel):
    answer_text: Optional[str] = Field(None, max_length=20000)
    answer_json: Optional[dict] = None
    duration_seconds: Optional[int] = Field(None, ge=0, le=36000)


class RecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    exercise_id: Optional[uuid.UUID] = None
    answer_text: str = ""
    score_json: Optional[dict] = None
    feedback_json: Optional[dict] = None
    response_correct: Optional[bool] = None
    model_name: Optional[str] = None
    prompt_version: Optional[str] = None
    submitted_at: datetime


class ProjectPitchIn(BaseModel):
    project_id: uuid.UUID
