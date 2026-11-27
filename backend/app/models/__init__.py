"""ORM 模型汇总（供 Alembic / create_all 使用）。"""
from app.db.base import Base
from app.models.user import User, UserProfile, RefreshToken
from app.models.project import Project
from app.models.document import Document, DocumentChunk
from app.models.ai_job import AiJob, AiUsageLog, AuditLog
from app.models.learning import LearningPlan, LearningPlanDocument, Lesson, Exercise
from app.models.practice import PracticeRecord

__all__ = [
    "Base",
    "User",
    "UserProfile",
    "RefreshToken",
    "Project",
    "Document",
    "DocumentChunk",
    "AiJob",
    "AiUsageLog",
    "AuditLog",
    "LearningPlan",
    "LearningPlanDocument",
    "Lesson",
    "Exercise",
    "PracticeRecord",
]
