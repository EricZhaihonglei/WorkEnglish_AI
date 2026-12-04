"""场景对话 AI 编排（阶段 7）：单轮回复与结束总结。"""
from __future__ import annotations

import json
import uuid as uuidlib
from functools import cache
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.gateway import ensure_daily_budget, get_gateway
from app.ai.schemas import ConversationSummaryOut, ConversationTurnOut
from app.db.session import get_session_factory
from app.models import Conversation, ConversationMessage, Project

PROMPT_DIR = Path(__file__).resolve().parents[1] / "ai" / "prompts"


@cache
def _load_prompt(filename: str) -> str:
    return (PROMPT_DIR / filename).read_text(encoding="utf-8")


def _compact_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def _project_facts(project: Optional[Project]) -> Dict[str, Any]:
    if project is None:
        return {}
    data = (project.ai_summary or {}).get("data") or {}
    return {
        "project_name": data.get("project_title") or project.name,
        "summary_zh": data.get("project_summary_zh", ""),
        "summary_en": data.get("project_summary_en", ""),
        "technologies": [t.get("name") for t in data.get("technologies", [])][:10],
        "tasks": [t.get("name") for t in data.get("tasks", [])][:10],
        "challenges": [t.get("name") for t in data.get("challenges", [])][:10],
    }


def _user_messages(messages: List[ConversationMessage], limit: int = 12) -> List[ConversationMessage]:
    """仅取用户与助手消息，按序返回最近若干条；system 消息不进入上下文。"""
    msgs = [m for m in messages if m.role in ("user", "assistant")]
    return msgs[-limit:]


async def generate_turn(
    session: AsyncSession,
    *,
    user_id: uuidlib.UUID,
    conversation: Conversation,
    project: Optional[Project],
    user_message: str,
    max_turns: int,
    messages: List[ConversationMessage],
) -> ConversationTurnOut:
    """生成单轮 AI 回复（含可选简短纠错）。"""
    await ensure_daily_budget(session, user_id)
    gateway = get_gateway()
    history = _user_messages(messages)
    turn = sum(1 for m in history if m.role == "user") + 1
    meta = {
        "scenario": conversation.scenario,
        "ai_role": conversation.ai_role,
        "learning_goal": conversation.learning_goal,
        "english_level": conversation.english_level,
        "message": user_message[:2000],
        "turn": turn,
        "max_turns": max_turns,
    }
    history_lines = "\n".join(f"[{m.role}] {m.content[:600]}" for m in history)
    prompt = (
        "[META] " + _compact_json(meta)
        + "\n[PROJECT_FACTS] " + _compact_json(_project_facts(project))
        + "\n[HISTORY]\n" + (history_lines or "(无)")
        + "\n[CURRENT_USER_MESSAGE]\n" + user_message
    )
    result: ConversationTurnOut = await gateway.generate(
        operation="conversation_turn",
        prompt_version="conversation_turn_v1",
        system_prompt=_load_prompt("conversation_turn_v1.md"),
        user_prompt=prompt,
        schema=ConversationTurnOut,
        session_factory=get_session_factory(),
        user_id=user_id,
        task_id=conversation.id,
        retry_on_output_error=1,
    )
    return result


async def generate_summary(
    session: AsyncSession,
    *,
    user_id: uuidlib.UUID,
    conversation: Conversation,
    project: Optional[Project],
    messages: List[ConversationMessage],
) -> ConversationSummaryOut:
    """结束会话时生成总结与五维评价。"""
    await ensure_daily_budget(session, user_id)
    gateway = get_gateway()
    msgs = _user_messages(messages, limit=40)
    user_lines = [m.content for m in msgs if m.role == "user"]
    meta = {
        "scenario": conversation.scenario,
        "learning_goal": conversation.learning_goal,
        "turns": len(user_lines),
    }
    prompt = (
        "[META] " + _compact_json(meta)
        + "\n[PROJECT_FACTS] " + _compact_json(_project_facts(project))
        + "\n[USER_UTTERANCES]\n" + "\n".join(f"- {line[:800]}" for line in user_lines)
    )
    result: ConversationSummaryOut = await gateway.generate(
        operation="conversation_summary",
        prompt_version="conversation_summary_v1",
        system_prompt=_load_prompt("conversation_summary_v1.md"),
        user_prompt=prompt,
        schema=ConversationSummaryOut,
        session_factory=get_session_factory(),
        user_id=user_id,
        task_id=conversation.id,
        retry_on_output_error=1,
    )
    return result
