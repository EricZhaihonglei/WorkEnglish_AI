"""API 依赖：当前用户鉴权（Bearer Access Token）。"""
from __future__ import annotations

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import forbidden, not_authenticated
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import User


async def get_current_user(request: Request, db: AsyncSession = Depends(get_db)) -> User:
    auth = request.headers.get("Authorization") or ""
    if not auth.startswith("Bearer "):
        raise not_authenticated()
    user_id = decode_access_token(auth[7:].strip())
    if user_id is None:
        raise not_authenticated()
    user = await db.get(User, user_id)
    if user is None:
        raise not_authenticated()
    if user.status != "active":
        raise forbidden()
    return user
