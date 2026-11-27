"""练习记录（含 AI 评价结果与模型/Prompt 版本，便于复核）。"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, JSONType, TimestampMixin, new_uuid, utcnow


class PracticeRecord(Base):
    __tablename__ = "practice_records"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    exercise_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("exercises.id", ondelete="SET NULL"), nullable=True, index=True
    )
    conversation_id: Mapped[Optional[uuid.UUID]] = mapped_column(nullable=True)  # Release 2
    answer_text: Mapped[str] = mapped_column(Text, default="")
    answer_json: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
    score_json: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)  # 分项得分
    feedback_json: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)  # AI 反馈
    response_correct: Mapped[Optional[bool]] = mapped_column(nullable=True)  # 客观题使用
    model_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    prompt_version: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    duration_seconds: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
