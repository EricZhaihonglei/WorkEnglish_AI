"""异步任务分发：EAGER 模式在同进程事件循环内执行；否则投递 Celery Worker。"""
from __future__ import annotations

import logging
import uuid
from typing import Callable, Dict

from fastapi import BackgroundTasks

from app.core.config import get_settings

logger = logging.getLogger(__name__)

ORCHESTRATION: Dict[str, str] = {
    "parse_document": "execute_parse_document",
    "analyze_project": "execute_analyze_project",
    "generate_course": "execute_generate_course",
}


async def dispatch_job(background_tasks: BackgroundTasks, job_type: str, job_id: uuid.UUID) -> None:
    settings = get_settings()
    if settings.celery_task_always_eager:
        from app.services import ai_orchestration as orch

        fn: Callable = getattr(orch, ORCHESTRATION[job_type])
        # BackgroundTasks 支持异步可调用对象：响应后在同一事件循环执行
        background_tasks.add_task(fn, str(job_id))
    else:
        from app.tasks.jobs import TASK_ROUTES

        TASK_ROUTES[job_type].delay(str(job_id))
        logger.info("任务 %s(%s) 已投递 Celery", job_type, job_id)
