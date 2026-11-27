"""学习计划（D1：来源文档关联表）、课程、练习题。"""
from __future__ import annotations

import uuid
from typing import Optional

from sqlalchemy import Column, ForeignKey, Integer, String, Table, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, JSONType, TimestampMixin, new_uuid

# V1.1 D1：计划-文档关联表（替代 JSONB 存外键，保证外键约束与删除检查）
learning_plan_documents = Table(
    "learning_plan_documents",
    Base.metadata,
    Column("plan_id", ForeignKey("learning_plans.id", ondelete="CASCADE"), primary_key=True),
    Column("document_id", ForeignKey("documents.id", ondelete="CASCADE"), primary_key=True),
)


class LearningPlan(Base, TimestampMixin):
    __tablename__ = "learning_plans"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    learning_goal: Mapped[str] = mapped_column(String(50), default="project_presentation")
    english_level: Mapped[str] = mapped_column(String(30), default="intermediate")
    estimated_minutes: Mapped[int] = mapped_column(Integer, default=0)
    generation_config: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")  # active/completed/archived

    lessons: Mapped[list["Lesson"]] = relationship(
        back_populates="plan", cascade="all, delete-orphan", order_by="Lesson.order_index"
    )
    documents = relationship("Document", secondary=learning_plan_documents, viewonly=True)


class LearningPlanDocument(Base):
    """V1.1 D1：计划-文档关联表（保证外键约束与删除检查）。"""

    __table__ = learning_plan_documents

    plan_id: Mapped[uuid.UUID]
    document_id: Mapped[uuid.UUID]


class Lesson(Base, TimestampMixin):
    __tablename__ = "lessons"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    learning_plan_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("learning_plans.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    order_index: Mapped[int] = mapped_column(Integer, default=0)
    objective: Mapped[str] = mapped_column(Text, default="")
    estimated_minutes: Mapped[int] = mapped_column(Integer, default=10)
    content_json: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
    source_references: Mapped[list] = mapped_column(JSONType, default=list)
    status: Mapped[str] = mapped_column(String(20), default="not_started")  # not_started/in_progress/completed

    plan: Mapped[LearningPlan] = relationship(back_populates="lessons")
    exercises: Mapped[list["Exercise"]] = relationship(
        back_populates="lesson", cascade="all, delete-orphan", order_by="Exercise.order_index"
    )


class Exercise(Base, TimestampMixin):
    __tablename__ = "exercises"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    lesson_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("lessons.id", ondelete="CASCADE"), nullable=True, index=True
    )
    exercise_type: Mapped[str] = mapped_column(String(40))  # choice/fill/translation_en2zh/translation_zh2en/rewrite/writing/project_pitch
    prompt: Mapped[str] = mapped_column(Text)
    content_json: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
    rubric_json: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
    order_index: Mapped[int] = mapped_column(Integer, default=0)

    lesson: Mapped[Optional[Lesson]] = relationship(back_populates="exercises")
