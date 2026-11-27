"""项目 Schema（D4：ai-summary 乐观锁请求体）。"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import DOMAINS, LEARNING_GOALS


def _check_domain(v: str) -> str:
    if v not in DOMAINS:
        raise ValueError(f"domain 必须是 {DOMAINS} 之一")
    return v


class ProjectCreateIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str = Field("", max_length=2000)
    domain: str = "Other"
    tech_stack: list[str] = Field(default_factory=list)
    learning_goal: Optional[str] = None
    custom_context: str = Field("", max_length=20000)

    _check_domain_v = field_validator("domain")(_check_domain)

    @field_validator("tech_stack")
    @classmethod
    def _check_stack(cls, v: list[str]) -> list[str]:
        cleaned = [s.strip()[:40] for s in v if s.strip()]
        if len(cleaned) > 30:
            raise ValueError("tech_stack 最多 30 项")
        return cleaned

    @field_validator("learning_goal")
    @classmethod
    def _check_goal(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in LEARNING_GOALS:
            raise ValueError(f"learning_goal 必须是 {LEARNING_GOALS} 之一")
        return v


class ProjectUpdateIn(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=2000)
    domain: Optional[str] = None
    tech_stack: Optional[list[str]] = None
    learning_goal: Optional[str] = None
    custom_context: Optional[str] = Field(None, max_length=20000)
    status: Optional[str] = None

    @field_validator("domain")
    @classmethod
    def _v_domain(cls, v: Optional[str]) -> Optional[str]:
        return _check_domain(v) if v is not None else v

    @field_validator("status")
    @classmethod
    def _v_status(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in ("active", "archived"):
            raise ValueError("status 必须是 active 或 archived")
        return v


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str
    domain: str
    tech_stack: list
    learning_goal: Optional[str] = None
    custom_context: str = ""
    status: str
    ai_summary_version: int = 0
    has_ai_summary: bool = False
    created_at: datetime
    updated_at: datetime


class ProjectDetailOut(ProjectOut):
    ai_summary: Optional[dict] = None
    document_count: int = 0
    lesson_count: int = 0


class AiSummaryPatchIn(BaseModel):
    expected_version: int = Field(ge=0)
    ai_summary: dict
