"""AI 输出 Schema 校验测试（10.3/10.7 约束）。"""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.ai.schemas import DimensionScore, EvaluationOut, LessonGenerationOut, PlanOutlineOut


def test_dimension_score_range():
    assert DimensionScore(score=5, status="assessed").score == 5
    with pytest.raises(ValidationError):
        DimensionScore(score=6, status="assessed")
    with pytest.raises(ValidationError):
        DimensionScore(score=None, status="assessed")
    assert DimensionScore(status="not_assessed").score is None


def test_evaluation_fills_missing_dimensions():
    out = EvaluationOut(dimensions={"task_completion": {"score": 4, "status": "assessed", "reason": "ok"}})
    assert len(out.dimensions) == 5
    assert out.dimensions["naturalness"].status == "not_assessed"
    assert out.dimensions["naturalness"].score is None


def test_evaluation_rejects_out_of_range_score():
    with pytest.raises(ValidationError):
        EvaluationOut(dimensions={"grammar_accuracy": {"score": 9, "status": "assessed"}})


def test_plan_outline_min_lessons():
    with pytest.raises(ValidationError):
        PlanOutlineOut(title="t", lessons=[])
    ok = PlanOutlineOut(title="t", lessons=[{"title": "L1", "focus_terms": ["x"]}])
    assert ok.lessons[0].estimated_minutes == 10


def test_lesson_generation_defaults():
    lesson = LessonGenerationOut(title="L", vocabulary=[{"term": "inference latency"}])
    assert lesson.vocabulary[0].item_type == "technical_term"
    assert lesson.vocabulary[0].is_general_supplement is False
