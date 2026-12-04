"""release2: conversations, vocabulary, review, analytics support

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-04
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

UUID = sa.Uuid()
JSONType = sa.JSON().with_variant(JSONB(), "postgresql")


def _ts_columns() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    ]


def upgrade() -> None:
    # 场景对话
    op.create_table(
        "conversations",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("user_id", UUID, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("project_id", UUID, sa.ForeignKey("projects.id", ondelete="SET NULL"), nullable=True),
        sa.Column("scenario", sa.String(50), nullable=False, server_default="project_presentation"),
        sa.Column("ai_role", sa.String(50), nullable=False, server_default="overseas_pm"),
        sa.Column("learning_goal", sa.String(50), nullable=False, server_default="project_presentation"),
        sa.Column("english_level", sa.String(30), nullable=False, server_default="intermediate"),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("summary_json", JSONType, nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        *_ts_columns(),
    )
    op.create_index("ix_conversations_user_id", "conversations", ["user_id"])
    op.create_index("ix_conversations_project_id", "conversations", ["project_id"])
    op.create_index("ix_conversations_status", "conversations", ["status"])

    op.create_table(
        "conversation_messages",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("conversation_id", UUID, sa.ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", UUID, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("content", sa.Text(), nullable=False, server_default=""),
        sa.Column("feedback_json", JSONType, nullable=True),
        sa.Column("sequence_no", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_conversation_messages_conversation_id", "conversation_messages", ["conversation_id"])
    op.create_index("ix_conversation_messages_user_id", "conversation_messages", ["user_id"])
    op.create_index("ix_conversation_messages_created_at", "conversation_messages", ["created_at"])

    # 个人词库与复习
    op.create_table(
        "vocabulary_items",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("user_id", UUID, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("project_id", UUID, sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=True),
        sa.Column("source_lesson_id", UUID, sa.ForeignKey("lessons.id", ondelete="SET NULL"), nullable=True),
        sa.Column("term", sa.String(255), nullable=False),
        sa.Column("normalized_term", sa.String(255), nullable=False),
        sa.Column("item_type", sa.String(30), nullable=False, server_default="technical_term"),
        sa.Column("part_of_speech", sa.String(40), nullable=True),
        sa.Column("definition_zh", sa.Text(), nullable=False, server_default=""),
        sa.Column("definition_en", sa.Text(), nullable=True),
        sa.Column("example_en", sa.Text(), nullable=False, server_default=""),
        sa.Column("example_zh", sa.Text(), nullable=False, server_default=""),
        sa.Column("collocations_json", JSONType, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("source_references", JSONType, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("mastery_status", sa.String(20), nullable=False, server_default="new"),
        sa.Column("is_favorite", sa.Boolean(), nullable=False, server_default=sa.false()),
        *_ts_columns(),
        sa.UniqueConstraint("user_id", "normalized_term", "project_id", name="uq_vocab_user_norm_project"),
    )
    op.create_index("ix_vocabulary_items_user_id", "vocabulary_items", ["user_id"])
    op.create_index("ix_vocabulary_items_project_id", "vocabulary_items", ["project_id"])
    op.create_index("ix_vocabulary_items_source_lesson_id", "vocabulary_items", ["source_lesson_id"])
    op.create_index("ix_vocabulary_items_mastery_status", "vocabulary_items", ["mastery_status"])
    op.create_index("ix_vocabulary_items_is_favorite", "vocabulary_items", ["is_favorite"])
    op.create_index("ix_vocab_user_norm_project", "vocabulary_items", ["user_id", "normalized_term", "project_id"])

    op.create_table(
        "review_schedules",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("user_id", UUID, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("vocabulary_item_id", UUID, sa.ForeignKey("vocabulary_items.id", ondelete="CASCADE"), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("interval_days", sa.Float(), nullable=False, server_default="0"),
        sa.Column("repetition_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("ease_factor", sa.Float(), nullable=False, server_default="2.5"),
        sa.Column("last_rating", sa.String(20), nullable=True),
        sa.Column("last_reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("user_id", "vocabulary_item_id", name="uq_review_user_item"),
    )
    op.create_index("ix_review_schedules_user_id", "review_schedules", ["user_id"])
    op.create_index("ix_review_schedules_vocabulary_item_id", "review_schedules", ["vocabulary_item_id"])
    op.create_index("ix_review_schedules_due_at", "review_schedules", ["due_at"])
    op.create_index("ix_review_user_due", "review_schedules", ["user_id", "due_at"])

    op.create_table(
        "review_records",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("user_id", UUID, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("vocabulary_item_id", UUID, sa.ForeignKey("vocabulary_items.id", ondelete="CASCADE"), nullable=False),
        sa.Column("rating", sa.String(20), nullable=False),
        sa.Column("response_correct", sa.Boolean(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_review_records_user_id", "review_records", ["user_id"])
    op.create_index("ix_review_records_vocabulary_item_id", "review_records", ["vocabulary_item_id"])
    op.create_index("ix_review_records_reviewed_at", "review_records", ["reviewed_at"])


def downgrade() -> None:
    op.drop_table("review_records")
    op.drop_table("review_schedules")
    op.drop_table("vocabulary_items")
    op.drop_table("conversation_messages")
    op.drop_table("conversations")
