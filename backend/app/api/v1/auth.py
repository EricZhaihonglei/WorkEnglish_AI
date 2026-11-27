"""认证路由：注册/登录/刷新（Cookie 轮换）/退出/当前用户/改密。

认证默认决策（V1.1 A1）：Refresh Token 经 HttpOnly+Secure+SameSite=Lax Cookie 承载并轮换；
Access Token 短期有效由前端内存持有；修改密码吊销该用户全部 Refresh Token。
"""
from __future__ import annotations

import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.errors import AppError, envelope
from app.core.rate_limit import get_login_limiter
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.db.base import ensure_aware, utcnow
from app.db.session import get_db
from app.models import RefreshToken, User, UserProfile
from app.schemas.auth import AuthOut, LoginIn, MeOut, PasswordChangeIn, ProfileOut, RegisterIn, UserOut
from app.services.audit import record_audit

router = APIRouter(prefix="/auth", tags=["auth"])

REFRESH_COOKIE = "we_refresh"


def set_refresh_cookie(response: Response, raw_token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        REFRESH_COOKIE,
        raw_token,
        max_age=settings.refresh_token_expire_days * 86400,
        httponly=True,
        secure=settings.app_env == "production",
        samesite="lax",
        path="/api/v1/auth",
    )


def clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(REFRESH_COOKIE, path="/api/v1/auth")


def _auth_payload(user: User, profile: UserProfile) -> dict:
    return AuthOut(
        access_token=create_access_token(user.id),
        user=UserOut.model_validate(user),
        profile=ProfileOut.model_validate(profile),
    ).model_dump()


async def _issue_refresh(db: AsyncSession, user: User) -> str:
    raw, token_hash = generate_refresh_token()
    expires = utcnow() + timedelta(days=get_settings().refresh_token_expire_days)
    db.add(RefreshToken(user_id=user.id, token_hash=token_hash, expires_at=expires))
    await db.commit()
    return raw


async def _get_profile(db: AsyncSession, user_id: uuid.UUID) -> UserProfile:
    profile = await db.scalar(select(UserProfile).where(UserProfile.user_id == user_id))
    if profile is None:  # 防御性创建（正常注册时已创建）
        profile = UserProfile(user_id=user_id)
        db.add(profile)
        await db.commit()
        await db.refresh(profile)
    return profile


@router.post("/register", status_code=201)
async def register(payload: RegisterIn, response: Response, db: AsyncSession = Depends(get_db)) -> dict:
    email = payload.email.strip().lower()
    existing = await db.scalar(select(User).where(User.email == email))
    if existing is not None:
        raise AppError("EMAIL_TAKEN", "该邮箱已注册，请直接登录。", 409)
    user = User(email=email, password_hash=hash_password(payload.password))
    profile = UserProfile(user=user, display_name=(payload.display_name or email.split("@")[0])[:80])
    user.profile = profile
    db.add(user)
    await db.commit()
    await db.refresh(user)
    profile = await _get_profile(db, user.id)  # 重新查询确保所有字段已加载（含列默认值）
    raw = await _issue_refresh(db, user)
    set_refresh_cookie(response, raw)
    return envelope(_auth_payload(user, profile))


@router.post("/login")
async def login(payload: LoginIn, request: Request, response: Response, db: AsyncSession = Depends(get_db)) -> dict:
    email = payload.email.strip().lower()
    ip = request.client.host if request.client else "-"
    limiter = get_login_limiter()
    key = f"{ip}:{email}"
    if not limiter.allow(key):
        raise AppError("RATE_LIMITED", "尝试次数过多，请稍后再试。", 429)
    user = await db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(user.password_hash, payload.password):
        limiter.record_failure(key)
        await record_audit(
            db, "login_failed", user_id=user.id if user else None, detail={"email_domain": email.split("@")[-1]}, ip=ip
        )
        raise AppError("INVALID_CREDENTIALS", "邮箱或密码不正确。", 401)
    if user.status != "active":
        raise AppError("ACCOUNT_DISABLED", "账号已被禁用，请联系管理员。", 403)
    limiter.reset(key)
    profile = await _get_profile(db, user.id)
    await db.refresh(profile)
    raw = await _issue_refresh(db, user)
    set_refresh_cookie(response, raw)
    return envelope(_auth_payload(user, profile))


@router.post("/refresh")
async def refresh(request: Request, response: Response, db: AsyncSession = Depends(get_db)) -> dict:
    raw = request.cookies.get(REFRESH_COOKIE)
    if not raw:
        raise AppError("NOT_AUTHENTICATED", "登录已过期，请重新登录。", 401)
    row = await db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(raw)))
    if row is None or row.revoked_at is not None or ensure_aware(row.expires_at) <= utcnow():
        clear_refresh_cookie(response)
        raise AppError("NOT_AUTHENTICATED", "登录已过期，请重新登录。", 401)
    # 轮换：吊销旧 Token，签发新 Token
    row.revoked_at = utcnow()
    await db.commit()
    user = await db.get(User, row.user_id)
    if user is None or user.status != "active":
        clear_refresh_cookie(response)
        raise AppError("NOT_AUTHENTICATED", "登录已过期，请重新登录。", 401)
    profile = await _get_profile(db, user.id)
    await db.refresh(profile)
    new_raw = await _issue_refresh(db, user)
    set_refresh_cookie(response, new_raw)
    return envelope(_auth_payload(user, profile))


@router.post("/logout")
async def logout(request: Request, response: Response, db: AsyncSession = Depends(get_db)) -> dict:
    raw = request.cookies.get(REFRESH_COOKIE)
    if raw:
        row = await db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(raw)))
        if row is not None and row.revoked_at is None:
            row.revoked_at = utcnow()
            await db.commit()
    clear_refresh_cookie(response)
    return envelope({"detail": "已退出登录"})


@router.get("/me")
async def me(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    profile = await _get_profile(db, user.id)
    await db.refresh(profile)
    return envelope(MeOut(user=UserOut.model_validate(user), profile=ProfileOut.model_validate(profile)).model_dump())


@router.post("/password/change")
async def password_change(
    payload: PasswordChangeIn,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    if not verify_password(user.password_hash, payload.old_password):
        raise AppError("INVALID_CREDENTIALS", "原密码不正确。", 401)
    user.password_hash = hash_password(payload.new_password)
    # 吊销该用户全部 Refresh Token（A1 安全闭环）
    tokens = (
        await db.execute(
            select(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
        )
    ).scalars().all()
    for t in tokens:
        t.revoked_at = utcnow()
    await db.commit()
    clear_refresh_cookie(response)
    ip = request.client.host if request.client else "-"
    await record_audit(db, "password_changed", user_id=user.id, ip=ip)
    return envelope({"detail": "密码已更新，请重新登录。"})
