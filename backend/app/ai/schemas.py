"""AI 结构化输出 Schema（文档 10.4~10.7）：所有模型输出必须经本模块校验。"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

DIMENSION_KEYS = ["task_completion", "technical_accuracy", "grammar_accuracy", "naturalness", "technical_vocabulary"]
ALLOWED_EXERCISE_TYPES = ["choice", "fill", "translation_zh2en", "translation_en2zh", "rewrite", "writing"]


class EvidenceItem(BaseModel):
    document_id: str = ""
    source_type: str = "paragraph"
    locator: dict = Field(default_factory=dict)
    quote: str = ""
    verified: Optional[bool] = None


class SourceItem(BaseModel):
    name: str
    description_zh: str = ""
    evidence: list[EvidenceItem] = []


class AnalysisBatchOut(BaseModel):
    """Map-Reduce 阶段：单个分批的局部结果（V1.1 S2）。"""

    topics: list[SourceItem] = []
    candidate_terms: list[str] = []
    facts: list[str] = []


class ProjectAnalysisOut(BaseModel):
    project_title: str = ""
    project_type: str = ""
    project_summary_zh: str = ""
    project_summary_en: str = ""
    technologies: list[SourceItem] = []
    topics: list[SourceItem] = []
    tasks: list[SourceItem] = []
    challenges: list[SourceItem] = []
    solutions: list[SourceItem] = []
    outcomes: list[SourceItem] = []
    recommended_learning_topics: list[str] = []
    unknowns: list[str] = []
    conflicts: list[str] = []


class OutlineLesson(BaseModel):
    title: str
    objective: str = ""
    estimated_minutes: int = Field(10, ge=1, le=120)
    focus_terms: list[str] = []


class PlanOutlineOut(BaseModel):
    title: str
    learning_goal: str = ""
    level: str = ""
    estimated_minutes: int = 0
    learning_objectives: list[str] = []
    lessons: list[OutlineLesson] = Field(min_length=1, max_length=12)


class VocabItemOut(BaseModel):
    term: str
    item_type: str = "technical_term"
    definition_zh: str = ""
    definition_en: str = ""
    example_en: str = ""
    example_zh: str = ""
    collocations: list[str] = []
    source_references: list[EvidenceItem] = []
    is_general_supplement: bool = False


class ExpressionItemOut(BaseModel):
    expression: str
    meaning_zh: str = ""
    example_en: str = ""
    example_zh: str = ""


class GrammarNoteOut(BaseModel):
    title: str
    explanation_zh: str = ""
    examples_en: list[str] = []


class ExampleItemOut(BaseModel):
    sentence_en: str
    sentence_zh: str = ""
    note_zh: str = ""


class ExerciseItemOut(BaseModel):
    exercise_type: str = "writing"
    prompt: str
    content: dict = Field(default_factory=dict)
    rubric: dict = Field(default_factory=dict)
    source_references: list[EvidenceItem] = []

    @field_validator("exercise_type")
    @classmethod
    def _v_type(cls, v: str) -> str:
        return v if v in ALLOWED_EXERCISE_TYPES else "writing"


class OutputTaskOut(BaseModel):
    title: str = ""
    instruction_zh: str = ""
    min_sentences: int = Field(2, ge=1, le=20)
    max_sentences: int = Field(5, ge=1, le=30)
    source_references: list[EvidenceItem] = []


class LessonGenerationOut(BaseModel):
    title: str
    objective: str = ""
    estimated_minutes: int = Field(10, ge=1, le=120)
    vocabulary: list[VocabItemOut] = []
    expressions: list[ExpressionItemOut] = []
    grammar_notes: list[GrammarNoteOut] = []
    examples: list[ExampleItemOut] = []
    reading: Optional[dict] = None
    exercises: list[ExerciseItemOut] = []
    output_task: Optional[OutputTaskOut] = None
    source_references: list[EvidenceItem] = []


class DimensionScore(BaseModel):
    score: Optional[int] = None
    status: Literal["assessed", "not_assessed"] = "not_assessed"
    reason: str = ""

    @model_validator(mode="after")
    def _check(self) -> DimensionScore:
        if self.status == "assessed":
            if self.score is None or not (0 <= self.score <= 5):
                raise ValueError("assessed 维度评分必须为 0~5 的整数")
        else:
            self.score = None
        return self


class FactCheckOut(BaseModel):
    status: Literal["consistent", "inconsistent", "unverified"] = "unverified"
    unsupported_claims: list[str] = []
    conflicting_claims: list[str] = []


class EvaluationOut(BaseModel):
    overall_summary_zh: str = ""
    dimensions: dict[str, DimensionScore] = Field(default_factory=dict)
    critical_errors: list[str] = []
    optional_improvements: list[str] = []
    corrected_answer: str = ""
    alternative_expressions: list[str] = []
    fact_check: FactCheckOut = Field(default_factory=FactCheckOut)
    recommended_phrases: list[str] = []
    next_practice_suggestion: str = ""

    @model_validator(mode="after")
    def _fill_dimensions(self) -> EvaluationOut:
        for key in DIMENSION_KEYS:
            if key not in self.dimensions:
                self.dimensions[key] = DimensionScore(status="not_assessed", score=None)
        return self


# ---------- 阶段 7：AI 场景对话 ----------
class ConversationTurnOut(BaseModel):
    """单轮对话：AI 回复 + 简短纠错（完整评价在结束时给出）。"""

    reply_en: str = ""
    hint_zh: str = ""
    correction_zh: str = ""
    should_continue: bool = True


class ConversationSummaryOut(BaseModel):
    """会话结束总结：复用五维评价 + 总结与练习建议。"""

    overall_summary_zh: str = ""
    dimensions: dict[str, DimensionScore] = Field(default_factory=dict)
    critical_errors: list[str] = []
    optional_improvements: list[str] = []
    recommended_phrases: list[str] = []
    next_practice_suggestion: str = ""

    @model_validator(mode="after")
    def _fill_dimensions(self) -> ConversationSummaryOut:
        for key in DIMENSION_KEYS:
            if key not in self.dimensions:
                self.dimensions[key] = DimensionScore(status="not_assessed", score=None)
        return self
