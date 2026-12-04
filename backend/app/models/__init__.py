"""ORM 模型汇总（供 Alembic / create_all 使用）。"""
from app.db.base import Base
from app.models.ai_job import AiJob, AiUsageLog, AuditLog
from app.models.conversation import Conversation, ConversationMessage
from app.models.document import Document, DocumentChunk
from app.models.learning import Exercise, LearningPlan, LearningPlanDocument, Lesson
from app.models.practice import PracticeRecord
from app.models.project import Project
from app.models.user import RefreshToken, User, UserProfile
from app.models.vocabulary import ReviewRecord, ReviewSchedule, VocabularyItem

__all__ = [
    "AiJob",
    "AiUsageLog",
    "AuditLog",
    "Base",
    "Conversation",
    "ConversationMessage",
    "Document",
    "DocumentChunk",
    "Exercise",
    "LearningPlan",
    "LearningPlanDocument",
    "Lesson",
    "PracticeRecord",
    "Project",
    "RefreshToken",
    "ReviewRecord",
    "ReviewSchedule",
    "User",
    "UserProfile",
    "VocabularyItem",
]
