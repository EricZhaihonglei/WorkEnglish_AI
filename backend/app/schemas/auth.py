"""认证相关 Schema。"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: Optional[str] = Field(None, max_length=80)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class PasswordChangeIn(BaseModel):
    old_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    role: str
    status: str
    created_at: datetime


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    display_name: str
    job_role: str
    technical_domains: list
    english_level: str
    primary_goal: str
    daily_goal_minutes: Optional[int] = None
    timezone: str
    onboarding_completed: bool
    daily_ai_token_budget: int = 0


class AuthOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
    profile: ProfileOut


class MeOut(BaseModel):
    user: UserOut
    profile: ProfileOut
