"""Auth and workspace schemas."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import ORMModel


class RegisterIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    email: EmailStr | None = None
    phone: str | None = None
    workspace_name: str | None = Field(default=None, max_length=120)


class LoginIn(BaseModel):
    identifier: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class TelegramLoginIn(BaseModel):
    init_data: str = Field(min_length=10)


class GoogleLoginIn(BaseModel):
    """The ID token (credential) handed back by Google Identity Services."""

    credential: str = Field(min_length=20)


class RefreshIn(BaseModel):
    refresh_token: str


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class UserOut(ORMModel):
    id: str
    full_name: str
    email: str | None
    phone: str | None
    telegram_id: int | None
    username: str | None
    is_platform_admin: bool
    created_at: datetime


class WorkspaceOut(ORMModel):
    id: str
    name: str
    business_type: str
    currency: str
    timezone: str
    logo_url: str | None
    settings: dict
    created_at: datetime


class MembershipOut(BaseModel):
    workspace: WorkspaceOut
    role: str
    permissions: list[str]


class AuthOut(BaseModel):
    user: UserOut
    workspace: WorkspaceOut | None = None
    role: str | None = None
    permissions: list[str] = []
    tokens: TokenOut


class WorkspaceCreateIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    business_type: str = "retail"
    currency: str = "EGP"
    timezone: str = "Africa/Cairo"


class WorkspaceUpdateIn(BaseModel):
    name: str | None = None
    business_type: str | None = None
    currency: str | None = None
    timezone: str | None = None
    logo_url: str | None = None
    settings: dict | None = None
