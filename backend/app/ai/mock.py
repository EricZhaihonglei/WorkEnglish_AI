"""Mock Provider（仅开发/测试）：从 Prompt 中的 [META]/[SOURCES]/[DIGEST]/[TERMS] 块生成确定性输出。

警告：Mock 输出为演示数据，不代表真实 AI 能力；生产环境必须使用 openai_compatible。
"""
from __future__ import annotations

import asyncio
import json
import re
from typing import Any, Dict, List, Optional, Tuple

_CAP_PHRASE = re.compile(r"\b[A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z0-9.]+){0,3}\b")


def _parse_sources(user_prompt: str) -> List[Dict[str, Any]]:
    sources: List[Dict[str, Any]] = []
    in_block = False
    for line in user_prompt.splitlines():
        if line.strip() == "[SOURCES]":
            in_block = True
            continue
        if in_block:
            s = line.strip()
            if not s:
                if sources:
                    break
                continue
            try:
                sources.append(json.loads(s))
            except json.JSONDecodeError:
                break
    return sources


def _parse_json_block(user_prompt: str, tag: str) -> Optional[dict]:
    m = re.search(rf"\[{tag}\]\s*(\{{.*?\}})", user_prompt, re.DOTALL)
    if not m:
        return None
    try:
        return json.loads(m.group(1))
    except json.JSONDecodeError:
        return None


def _parse_list_block(user_prompt: str, tag: str) -> List[str]:
    m = re.search(rf"\[{tag}\](.*?)(?:\n\[|$)", user_prompt, re.DOTALL)
    if not m:
        return []
    return [ln.strip("- ").strip() for ln in m.group(1).splitlines() if ln.strip("- ").strip()]


def _evidence(sources: List[Dict[str, Any]], idx: int = 0) -> List[Dict[str, Any]]:
    if not sources:
        return []
    s = sources[min(idx, len(sources) - 1)]
    return [
        {
            "document_id": str(s.get("document_id", "")),
            "source_type": s.get("source_type", "paragraph"),
            "locator": s.get("locator", {}),
            "quote": str(s.get("snippet", ""))[:200],
        }
    ]


def _terms_from(sources: List[Dict[str, Any]], limit: int = 6) -> List[str]:
    seen: Dict[str, None] = {}
    for s in sources:
        for m in _CAP_PHRASE.findall(str(s.get("snippet", ""))):
            m = m.strip()
            if 3 <= len(m) <= 40:
                seen.setdefault(m, None)
            if len(seen) >= limit:
                break
        if len(seen) >= limit:
            break
    return list(seen.keys())


class MockProvider:
    name = "mock"
    model = "mock-llm-v1"

    def __init__(self) -> None:
        self.last_usage: Tuple[Optional[int], Optional[int]] = (120, 260)

    async def generate_structured(
        self,
        operation: str,
        system_prompt: str,
        user_prompt: str,
        max_output_tokens: Optional[int] = None,
    ) -> dict:
        await asyncio.sleep(0)  # 保持异步语义
        sources = _parse_sources(user_prompt)
        meta = _parse_json_block(user_prompt, "META") or {}
        digest = _parse_json_block(user_prompt, "DIGEST") or {}

        if operation == "project_analysis_batch":
            terms = _terms_from(sources)
            topics = [
                {"name": t, "description_zh": "（Mock 局部主题）", "evidence": _evidence(sources, i)}
                for i, t in enumerate(terms[:3])
            ]
            facts = [str(s.get("snippet", ""))[:80] for s in sources[:2]]
            return {"topics": topics, "candidate_terms": terms, "facts": facts}

        if operation == "project_analysis":
            terms = [str(t) for t in (digest.get("candidate_terms") or [])][:6] or _terms_from(sources)
            ev = _evidence(sources)
            project_title = str(meta.get("project_name") or "Untitled Project")
            return {
                "project_title": project_title,
                "project_type": str(meta.get("domain") or "AI Model Deployment"),
                "project_summary_zh": f"（Mock 示例摘要）项目 {project_title} 涉及 {', '.join(terms[:3]) or '核心技术'} 等主题。",
                "project_summary_en": f"(Mock sample) The project {project_title} focuses on {', '.join(terms[:3]) or 'core technologies'}.",
                "technologies": [{"name": t, "description_zh": "", "evidence": ev} for t in terms[:4]],
                "topics": [{"name": t, "description_zh": "", "evidence": ev} for t in (digest.get("topics") or terms)[:4]],
                "tasks": [],
                "challenges": [{"name": "Performance optimization", "description_zh": "（Mock）性能优化挑战", "evidence": ev}],
                "solutions": [],
                "outcomes": [],
                "recommended_learning_topics": terms[:3],
                "unknowns": ["资料未明确用户具体职责"],
                "conflicts": [],
            }

        if operation == "course_outline":
            focus = _parse_list_block(user_prompt, "TERMS")[:6]
            base_terms = focus or _terms_from(sources) or ["model deployment", "inference latency"]
            templates = [
                ("Core Vocabulary for {}".format(meta.get("project_name") or "the Project"), "掌握项目核心术语"),
                ("Explaining the Architecture", "用英语描述系统架构与流程"),
                ("Presenting Challenges and Results", "表达技术挑战、方案与结果"),
            ]
            lessons = [
                {
                    "title": t,
                    "objective": obj,
                    "estimated_minutes": int(meta.get("minutes_per_lesson") or 12),
                    "focus_terms": base_terms[:2],
                }
                for t, obj in templates
            ]
            return {
                "title": f"Project English: {meta.get('project_name') or 'My Project'}",
                "learning_goal": meta.get("learning_goal") or "project_presentation",
                "level": meta.get("english_level") or "intermediate",
                "estimated_minutes": sum(l["estimated_minutes"] for l in lessons),
                "learning_objectives": ["Introduce the project", "Describe the process", "Explain results"],
                "lessons": lessons,
            }

        if operation == "lesson_generation":
            terms = _parse_list_block(user_prompt, "TERMS") or _terms_from(sources) or ["model deployment"]
            ev = _evidence(sources)
            vocab = [
                {
                    "term": t,
                    "item_type": "technical_term",
                    "definition_zh": f"（Mock 解释）{t} 的中文释义。",
                    "definition_en": f"Mock definition of {t}.",
                    "example_en": f"We use {t} in this project.",
                    "example_zh": "我们在本项目中使用它。",
                    "collocations": [f"measure {t}", f"reduce {t}"],
                    "source_references": ev,
                    "is_general_supplement": False,
                }
                for t in terms[:4]
            ]
            return {
                "title": str(meta.get("lesson_title") or (terms[0] if terms else "Lesson")),
                "objective": str(meta.get("lesson_objective") or "掌握核心术语"),
                "estimated_minutes": int(meta.get("minutes_per_lesson") or 12),
                "vocabulary": vocab,
                "expressions": [
                    {"expression": "We rolled out ...", "meaning_zh": "我们上线了……", "example_en": "We rolled out the new service last week.", "example_zh": "我们上周上线了新服务。"},
                    {"expression": "The bottleneck is ...", "meaning_zh": "瓶颈在于……", "example_en": "The bottleneck is the inference latency.", "example_zh": "瓶颈在于推理延迟。"},
                ],
                "grammar_notes": [
                    {"title": "Present perfect for progress", "explanation_zh": "（Mock）用现在完成时描述已完成的进展。", "examples_en": ["We have deployed the model to production."]}
                ],
                "examples": [{"sentence_en": "Our service cut inference latency by 30%.", "sentence_zh": "我们的服务将推理延迟降低了 30%。", "note_zh": "（Mock 通用示例）"}],
                "reading": None,
                "exercises": [
                    {"exercise_type": "choice", "prompt": f"Which phrase matches '{terms[0]}'?", "content": {"options": [f"use {terms[0]}", "delete data"], "correct_index": 0}, "rubric": {}, "source_references": []},
                    {"exercise_type": "fill", "prompt": "Complete: We need to reduce the ____ (推理延迟).", "content": {"accepted_answers": ["inference latency", "latency"]}, "rubric": {}, "source_references": []},
                    {"exercise_type": "translation_zh2en", "prompt": "把这句话翻译成英文：我们已经把模型部署到生产环境。", "content": {}, "rubric": {"key_points": ["present perfect", "deploy"]}, "source_references": []},
                    {"exercise_type": "writing", "prompt": "用 2-3 句英文描述你在项目中的职责。", "content": {}, "rubric": {"min_sentences": 2, "max_sentences": 3}, "source_references": []},
                ],
                "output_task": {"title": "Project pitch", "instruction_zh": "用 3-5 句英文介绍这个项目的背景与成果。", "min_sentences": 3, "max_sentences": 5, "source_references": ev},
                "source_references": ev,
            }

        if operation == "answer_evaluation":
            answer = str(meta.get("answer") or "")
            return {
                "overall_summary_zh": "（Mock 评价）回答覆盖了主要信息，表达基本清楚。",
                "dimensions": {
                    "task_completion": {"score": 4, "status": "assessed", "reason": "覆盖关键信息"},
                    "technical_accuracy": {"score": 4, "status": "assessed", "reason": "与项目资料一致"},
                    "grammar_accuracy": {"score": 3, "status": "assessed", "reason": "存在少量语法瑕疵"},
                    "naturalness": {"score": 3, "status": "assessed", "reason": "表达可以更自然"},
                    "technical_vocabulary": {"score": 4, "status": "assessed", "reason": "术语使用正确"},
                },
                "critical_errors": [],
                "optional_improvements": ["可使用更具体的数字说明结果"],
                "corrected_answer": answer,
                "alternative_expressions": ["We shipped the feature ahead of schedule."],
                "fact_check": {"status": "consistent", "unsupported_claims": [], "conflicting_claims": []},
                "recommended_phrases": ["as a result", "which reduced latency"],
                "next_practice_suggestion": "尝试用同样结构描述另一个项目阶段。",
            }

        if operation == "conversation_turn":
            message = str(meta.get("message") or "").strip()
            scenario = str(meta.get("scenario") or "project_presentation")
            turn = int(meta.get("turn") or 1)
            max_turns = int(meta.get("max_turns") or 8)
            questions = {
                "project_presentation": "Could you walk me through the background of your project and your role in it?",
                "status_update": "What progress have you made this week, and what is blocking you right now?",
                "architecture": "Can you explain the architecture of your system and the main trade-offs behind it?",
                "troubleshooting": "Let's debug this together. What symptom did you observe first?",
                "code_review": "Walk me through this change. Why did you choose this approach?",
                "technical_interview": "Tell me about a technical challenge you solved and how you measured the result.",
                "meeting": "Before we start, could you summarize the agenda from your side?",
            }
            reply = questions.get(scenario, "Could you tell me more about your project in English?")
            if turn > 1:
                reply = "Thanks for the details. " + reply
            return {
                "reply_en": reply,
                "hint_zh": "（Mock 中文提示）请用英文围绕当前任务作答。",
                "correction_zh": "（Mock 纠错）表达基本清楚，可补充具体数字。" if message else "",
                "should_continue": turn < max_turns,
            }

        if operation == "conversation_summary":
            turns = int(meta.get("turns") or 1)
            return {
                "overall_summary_zh": f"（Mock 总结）本场对话共 {turns} 轮，你完成了主要表达任务。",
                "dimensions": {
                    "task_completion": {"score": 4, "status": "assessed", "reason": "完成主要任务"},
                    "technical_accuracy": {"score": 4, "status": "assessed", "reason": "与项目资料一致"},
                    "grammar_accuracy": {"score": 3, "status": "assessed", "reason": "少量语法瑕疵"},
                    "naturalness": {"score": 3, "status": "assessed", "reason": "表达可更自然"},
                    "technical_vocabulary": {"score": 4, "status": "assessed", "reason": "术语使用正确"},
                },
                "critical_errors": [],
                "optional_improvements": ["尝试用更具体的数字说明结果"],
                "recommended_phrases": ["as a result", "in terms of"],
                "next_practice_suggestion": "用相同结构再练习一次项目进度汇报。",
            }

        raise ValueError(f"unknown mock operation: {operation}")
