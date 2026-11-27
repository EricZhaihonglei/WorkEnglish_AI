"""健康检查：DB / 存储 / LLM 配置状态（不泄露密钥）。"""
from __future__ import annotations

from sqlalchemy import text

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import envelope
from app.db.session import get_db

router = APIRouter(tags=["health"])


@router.get("/health")
async def health(db: AsyncSession = Depends(get_db)) -> dict:
    settings = get_settings()
    db_ok = True
    try:
        await db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return envelope(
        {
            "status": "ok" if db_ok else "degraded",
            "app_env": settings.app_env,
            "storage_backend": settings.storage_backend,
            "llm_provider": settings.llm_provider,
            "llm_configured": settings.llm_provider == "mock"
            or bool(settings.llm_base_url and settings.llm_api_key and settings.llm_model),
            "database": "ok" if db_ok else "error",
        }
    )
