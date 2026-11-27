"""Celery 应用。EAGER 模式（CELERY_TASK_ALWAYS_EAGER=true）时不经 Redis，同进程执行。"""
from __future__ import annotations

from celery import Celery

from app.core.config import get_settings

_settings = get_settings()

celery_app = Celery(
    "workenglish",
    broker=_settings.celery_broker_url,
    backend=_settings.celery_result_backend,
    include=["app.tasks.jobs"],
)
celery_app.conf.update(
    task_track_started=True,
    worker_max_tasks_per_child=20,
    task_always_eager=False,  # 分发层已按配置分流；Worker 侧始终真实执行
)
