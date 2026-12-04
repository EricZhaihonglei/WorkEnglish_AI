"""个人词库与间隔复习（阶段 8）。"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, JSONType, TimestampMixin, new_uuid, utcnow


class VocabularyItem(Base, TimestampMixin):
    __tablename__ = "vocabulary_items"
    # V1.1 D2：用户级词条（project_id 为空）也需要去重；SQLite/低版本 PG 用部分唯一索引兜底。
    __table_args__ = (
        Index("ix_vocab_user_norm_project", "user_id", "normalized_term", "project_id"),
        UniqueConstraint("user_id", "normalized_term", "project_id", name="uq_vocab_user_norm_project"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    project_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=True, index=True
    )
    source_lesson_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("lessons.id", ondelete="SET NULL"), nullable=True, index=True
    )
    term: Mapped[str] = mapped_column(String(255))
    normalized_term: Mapped[str] = mapped_column(String(255))
    item_type: Mapped[str] = mapped_column(String(30), default="technical_term")
    part_of_speech: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    definition_zh: Mapped[str] = mapped_column(Text, default="")
    definition_en: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    example_en: Mapped[str] = mapped_column(Text, default="")
    example_zh: Mapped[str] = mapped_column(Text, default="")
    collocations_json: Mapped[list] = mapped_column(JSONType, default=list)
    source_references: Mapped[list] = mapped_column(JSONType, default=list)
    mastery_status: Mapped[str] = mapped_column(String(20), default="new", index=True)  # new/learning/reviewing/mastered
    is_favorite: Mapped[bool] = mapped_column(Boolean, default=False, index=True)


class ReviewSchedule(Base):
    __tablename__ = "review_schedules"
    # V1.1 S8：(user_id, due_at) 高频查询显式索引
    __table_args__ = (
        Index("ix_review_user_due", "user_id", "due_at"),
        UniqueConstraint("user_id", "vocabulary_item_id", name="uq_review_user_item"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    vocabulary_item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("vocabulary_items.id", ondelete="CASCADE"), index=True
    )
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    interval_days: Mapped[float] = mapped_column(Float, default=0.0)
    repetition_count: Mapped[int] = mapped_column(Integer, default=0)
    ease_factor: Mapped[float] = mapped_column(Float, default=2.5)
    last_rating: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    last_reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class ReviewRecord(Base):
    __tablename__ = "review_records"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    vocabulary_item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("vocabulary_items.id", ondelete="CASCADE"), index=True
    )
    rating: Mapped[str] = mapped_column(String(20))
    response_correct: Mapped[Optional[bool]] = mapped_column(nullable=True)
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
