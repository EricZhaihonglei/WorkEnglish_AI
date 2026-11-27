"""Celery 任务：包装异步编排函数（Worker 进程内运行 asyncio 事件循环）。"""
from __future__ import annotations

import asyncio
from typing import Any

from app.tasks.celery_app import celery_app


def _run(orchestration_fn_name: str, job_id: Any) -> None:
    from app.services import ai_orchestration as orch

    asyncio.run(getattr(orch, orchestration_fn_name)(str(job_id)))


@celery_app.task(name="workenglish.parse_document")
def parse_document_task(job_id: Any) -> None:
    _run("execute_parse_document", job_id)


@celery_app.task(name="workenglish.analyze_project")
def analyze_project_task(job_id: Any) -> None:
    _run("execute_analyze_project", job_id)


@celery_app.task(name="workenglish.generate_course")
def generate_course_task(job_id: Any) -> None:
    _run("execute_generate_course", job_id)


TASK_ROUTES = {
    "parse_document": parse_document_task,
    "analyze_project": analyze_project_task,
    "generate_course": generate_course_task,
}
