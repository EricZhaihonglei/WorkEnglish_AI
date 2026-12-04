"""个人词库与复习 Schema（阶段 8）。"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

ITEM_TYPES = ["technical_term", "work_expression", "general_vocabulary", "phrase"]
MASTERY_STATUSES = ["new", "learning", "reviewing", "mastered"]
RATINGS = ["again", "hard", "good", "easy"]


class VocabularyCreateIn(BaseModel):
    project_id: Optional[uuid.UUID] = None
    source_lesson_id: Optional[uuid.UUID] = None
    term: str = Field(min_length=1, max_length=255)
    item_type: str = "technical_term"
    part_of_speech: Optional[str] = Field(None, max_length=40)
    definition_zh: str = Field("", max_length=2000)
    definition_en: Optional[str] = Field(None, max_length=2000)
    example_en: str = Field("", max_length=2000)
    example_zh: str = Field("", max_length=2000)
    collocations: list[str] = Field(default_factory=list)
    source_references: list[dict] = Field(default_factory=list)

    @field_validator("item_type")
    @classmethod
    def _v_type(cls, v: str) -> str:
        return v if v in ITEM_TYPES else "technical_term"


class VocabularyPatchIn(BaseModel):
    term: Optional[str] = Field(None, min_length=1, max_length=255)
    definition_zh: Optional[str] = Field(None, max_length=2000)
    definition_en: Optional[str] = Field(None, max_length=2000)
    example_en: Optional[str] = Field(None, max_length=2000)
    example_zh: Optional[str] = Field(None, max_length=2000)
    collocations: Optional[list[str]] = None
    mastery_status: Optional[str] = None

    @field_validator("mastery_status")
    @classmethod
    def _v_status(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return v if v in MASTERY_STATUSES else "new"


class VocabularyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: Optional[uuid.UUID] = None
    source_lesson_id: Optional[uuid.UUID] = None
    term: str
    normalized_term: str
    item_type: str
    part_of_speech: Optional[str] = None
    definition_zh: str
    definition_en: Optional[str] = None
    example_en: str
    example_zh: str
    collocations_json: list[str] = []
    source_references: list = []
    mastery_status: str
    is_favorite: bool
    created_at: datetime


class ReviewSubmitIn(BaseModel):
    rating: str
    response_correct: Optional[bool] = None

    @field_validator("rating")
    @classmethod
    def _v_rating(cls, v: str) -> str:
        return v if v in RATINGS else "good"


class ReviewScheduleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    vocabulary_item_id: uuid.UUID
    due_at: datetime
    interval_days: float
    repetition_count: int
    ease_factor: float
    last_rating: Optional[str] = None
    last_reviewed_at: Optional[datetime] = None
    item: Optional[VocabularyOut] = None


class ReviewRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    vocabulary_item_id: uuid.UUID
    rating: str
    response_correct: Optional[bool] = None
    reviewed_at: datetime
