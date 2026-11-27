"""学习项目。ai_summary 带版本号用于乐观锁（V1.1 D4）。"""
from __future__ import annotations

import uuid
from typing import Optional

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, JSONType, TimestampMixin, new_uuid


class Project(Base, TimestampMixin):
    __tablename__ = "projects"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text, default="")
    domain: Mapped[str] = mapped_column(String(50), default="Other")
    tech_stack: Mapped[list] = mapped_column(JSONType, default=list)
    learning_goal: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    custom_context: Mapped[str] = mapped_column(Text, default="")
    # AI 项目理解摘要（结构化 JSON），version 用于乐观锁与变更追溯
    ai_summary: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
    ai_summary_version: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="active")  # active | archived
