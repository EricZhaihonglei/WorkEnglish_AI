"""API v1 路由聚合。"""
from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import (
    admin,
    analytics,
    auth,
    conversations,
    dashboard,
    documents,
    health,
    jobs,
    learning_plans,
    lessons,
    practice,
    profile,
    projects,
    vocabulary,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(profile.router)
api_router.include_router(dashboard.router)
api_router.include_router(projects.router)
api_router.include_router(documents.router)
api_router.include_router(jobs.router)
api_router.include_router(learning_plans.router)
api_router.include_router(lessons.router)
api_router.include_router(practice.router)
api_router.include_router(conversations.router)
api_router.include_router(vocabulary.router)
api_router.include_router(analytics.router)
api_router.include_router(admin.router)
