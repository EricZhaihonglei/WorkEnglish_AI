"""公共枚举常量、分页与 Job Schema。"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

DOMAINS = ["AI", "Backend", "DevOps", "Cloud Native", "Data", "Product", "Other"]
LEARNING_GOALS = [
    "project_presentation",
    "technical_reading",
    "technical_meeting",
    "work_writing",
    "technical_interview",
    "general_work_communication",
]
ENGLISH_LEVELS = ["beginner", "elementary", "intermediate", "upper_intermediate", "advanced"]
ALLOWED_CONTENT_TYPES = ["vocabulary", "expressions", "grammar", "reading", "writing"]
ALLOWED_UPLOAD_EXTENSIONS = [".pdf", ".docx", ".pptx", ".txt", ".md"]
MAX_JOB_RETRIES = 3


def parse_pagination(page: int, page_size: int) -> tuple[int, int, int]:
    page = max(1, page)
    page_size = min(max(1, page_size), 100)
    return page, page_size, (page - 1) * page_size


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    job_type: str
    status: str
    progress: int = 0
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    result_ref: Optional[dict] = None


class JobStatusMessage(BaseModel):
    id: uuid.UUID
    job_type: str
    status: str
    progress: int = 0
    message: str = ""
