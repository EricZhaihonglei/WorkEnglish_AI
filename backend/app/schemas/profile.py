"""个人档案 Schema。"""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import ENGLISH_LEVELS, LEARNING_GOALS


class ProfileUpdateIn(BaseModel):
    display_name: Optional[str] = Field(None, max_length=80)
    job_role: Optional[str] = Field(None, max_length=80)
    technical_domains: Optional[list[str]] = None
    english_level: Optional[str] = None
    primary_goal: Optional[str] = None
    daily_goal_minutes: Optional[int] = Field(None, ge=5, le=600)
    timezone: Optional[str] = Field(None, max_length=64)

    @field_validator("english_level")
    @classmethod
    def _check_level(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in ENGLISH_LEVELS:
            raise ValueError(f"english_level 必须是 {ENGLISH_LEVELS} 之一")
        return v

    @field_validator("primary_goal")
    @classmethod
    def _check_goal(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in LEARNING_GOALS:
            raise ValueError(f"primary_goal 必须是 {LEARNING_GOALS} 之一")
        return v

    @field_validator("technical_domains")
    @classmethod
    def _check_domains(cls, v: Optional[list[str]]) -> Optional[list[str]]:
        if v is not None and len(v) > 20:
            raise ValueError("technical_domains 最多 20 项")
        return v
