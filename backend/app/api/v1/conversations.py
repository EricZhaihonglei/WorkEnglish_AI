"""场景对话路由（阶段 7）。"""
from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.errors import AppError, envelope, not_found
from app.core.rate_limit import check_rate_limit
from app.db.session import get_db
from app.models import Conversation, ConversationMessage, Project, User
from app.schemas.common import parse_pagination
from app.schemas.conversation import (
    ConversationCreateIn,
    ConversationListItem,
    ConversationOut,
    MessageOut,
    MessageSendIn,
)
from app.services.conversation_service import generate_summary, generate_turn

router = APIRouter(tags=["conversations"])

MAX_TURNS = 12
MAX_MESSAGES = MAX_TURNS * 2 + 2


async def _load_messages(db: AsyncSession, conversation_id: uuid.UUID) -> list[ConversationMessage]:
    """显式加载消息（异步会话禁止隐式懒加载）。"""
    return (
        await db.execute(
            select(ConversationMessage)
            .where(ConversationMessage.conversation_id == conversation_id)
            .order_by(ConversationMessage.sequence_no.asc())
        )
    ).scalars().all()


def _visible(messages: list[ConversationMessage]) -> list[ConversationMessage]:
    """system 消息不通过 API 暴露。"""
    return [m for m in messages if m.role in ("user", "assistant")]


async def _conversation_out(db: AsyncSession, c: Conversation, include_messages: bool = False) -> dict:
    messages = _visible(await _load_messages(db, c.id))
    payload = ConversationOut.model_validate(c).model_dump()
    payload["message_count"] = len(messages)
    if include_messages:
        payload["messages"] = [MessageOut.model_validate(m).model_dump() for m in messages]
    return payload


async def _get_owned(db: AsyncSession, conversation_id: uuid.UUID, user: User) -> Conversation:
    c = await db.get(Conversation, conversation_id)
    if c is None or c.user_id != user.id:
        raise not_found("会话不存在。")
    return c


async def _project_for(db: AsyncSession, project_id: Optional[uuid.UUID], user: User) -> Optional[Project]:
    if project_id is None:
        return None
    project = await db.get(Project, project_id)
    if project is None or project.user_id != user.id:
        raise not_found("项目不存在。")
    return project


@router.post("/conversations", status_code=201)
async def create_conversation(
    payload: ConversationCreateIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    project = await _project_for(db, payload.project_id, user)
    conversation = Conversation(
        user_id=user.id,
        project_id=project.id if project else None,
        scenario=payload.scenario,
        ai_role=payload.ai_role,
        learning_goal=payload.learning_goal,
        english_level=payload.english_level,
        status="active",
    )
    db.add(conversation)
    await db.commit()
    await db.refresh(conversation)
    return envelope(await _conversation_out(db, conversation, include_messages=True))


@router.get("/conversations")
async def list_conversations(
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    page, size, offset = parse_pagination(page, page_size)
    total = await db.scalar(
        select(func.count()).select_from(Conversation).where(Conversation.user_id == user.id)
    )
    rows = (
        await db.execute(
            select(Conversation)
            .where(Conversation.user_id == user.id)
            .order_by(Conversation.created_at.desc())
            .offset(offset)
            .limit(size)
        )
    ).scalars().all()
    items = []
    for c in rows:
        item = ConversationListItem.model_validate(c).model_dump()
        item["message_count"] = len(_visible(await _load_messages(db, c.id)))
        items.append(item)
    return envelope(items, meta={"page": page, "page_size": size, "total": int(total or 0)})


@router.get("/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    c = await _get_owned(db, conversation_id, user)
    return envelope(await _conversation_out(db, c, include_messages=True))


@router.post("/conversations/{conversation_id}/messages", status_code=201)
async def send_message(
    conversation_id: uuid.UUID,
    payload: MessageSendIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    c = await _get_owned(db, conversation_id, user)
    if c.status != "active":
        raise AppError("CONVERSATION_ENDED", "该会话已结束，请新建会话。", 409)
    check_rate_limit(f"conversation_msg:{user.id}", limit=30, window_seconds=60)
    messages = await _load_messages(db, c.id)
    user_turns = sum(1 for m in messages if m.role == "user")
    if user_turns >= MAX_TURNS:
        raise AppError("TURN_LIMIT_REACHED", "已达到本会话轮次上限，请结束会话并生成总结。", 409)
    if len(messages) >= MAX_MESSAGES:
        raise AppError("TURN_LIMIT_REACHED", "会话消息数量已达上限，请结束会话。", 409)

    project = await _project_for(db, c.project_id, user)
    content = payload.content.strip()
    if not content:
        raise AppError("VALIDATION_ERROR", "消息不能为空。", 422)

    # 先落用户消息，再生成 AI 回复（生成失败时用户消息仍保留，可重试）
    user_msg = ConversationMessage(
        conversation_id=c.id, user_id=user.id, role="user", content=content,
        sequence_no=len(messages) + 1,
    )
    db.add(user_msg)
    await db.commit()
    await db.refresh(user_msg)

    turn = await generate_turn(
        db, user_id=user.id, conversation=c, project=project,
        user_message=content, max_turns=MAX_TURNS, messages=messages,
    )
    assistant_msg = ConversationMessage(
        conversation_id=c.id, user_id=user.id, role="assistant", content=turn.reply_en,
        feedback_json={"hint_zh": turn.hint_zh, "correction_zh": turn.correction_zh,
                       "should_continue": turn.should_continue},
        sequence_no=len(messages) + 2,
    )
    db.add(assistant_msg)
    await db.commit()
    await db.refresh(assistant_msg)
    return envelope(await _conversation_out(db, c, include_messages=True))


@router.post("/conversations/{conversation_id}/complete")
async def complete_conversation(
    conversation_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    c = await _get_owned(db, conversation_id, user)
    if c.status == "completed":
        return envelope(await _conversation_out(db, c, include_messages=True))
    from app.db.base import utcnow

    messages = _visible(await _load_messages(db, c.id))
    if not any(m.role == "user" for m in messages):
        raise AppError("VALIDATION_ERROR", "还没有用户发言，无法生成总结。", 422)

    project = await _project_for(db, c.project_id, user)
    summary = await generate_summary(db, user_id=user.id, conversation=c, project=project, messages=messages)
    c.summary_json = summary.model_dump()
    c.status = "completed"
    c.ended_at = utcnow()
    await db.commit()
    await db.refresh(c)
    return envelope(await _conversation_out(db, c, include_messages=True))


@router.delete("/conversations/{conversation_id}")
async def delete_conversation(
    conversation_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    c = await _get_owned(db, conversation_id, user)
    await db.delete(c)
    await db.commit()
    return envelope(None)
