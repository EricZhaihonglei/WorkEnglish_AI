"""场景对话 Schema（阶段 7）。"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

SCENARIOS = [
    "project_presentation",
    "status_update",
    "architecture",
    "troubleshooting",
    "code_review",
    "technical_interview",
    "meeting",
]
AI_ROLES = ["overseas_pm", "tech_lead", "colleague", "interviewer", "client"]


class ConversationCreateIn(BaseModel):
    project_id: Optional[uuid.UUID] = None
    scenario: str = "project_presentation"
    ai_role: str = "overseas_pm"
    learning_goal: str = "project_presentation"
    english_level: str = "intermediate"

    @field_validator("scenario")
    @classmethod
    def _v_scenario(cls, v: str) -> str:
        return v if v in SCENARIOS else "project_presentation"

    @field_validator("ai_role")
    @classmethod
    def _v_role(cls, v: str) -> str:
        return v if v in AI_ROLES else "overseas_pm"


class MessageSendIn(BaseModel):
    content: str = Field(min_length=1, max_length=4000)


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: str
    content: str
    feedback_json: Optional[dict] = None
    sequence_no: int
    created_at: datetime


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: Optional[uuid.UUID] = None
    scenario: str
    ai_role: str
    learning_goal: str
    english_level: str
    status: str
    summary_json: Optional[dict] = None
    started_at: datetime
    ended_at: Optional[datetime] = None
    created_at: datetime
    message_count: int = 0


class ConversationListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: Optional[uuid.UUID] = None
    scenario: str
    ai_role: str
    learning_goal: str
    status: str
    started_at: datetime
    created_at: datetime
    message_count: int = 0
