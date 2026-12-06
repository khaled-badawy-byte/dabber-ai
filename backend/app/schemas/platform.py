"""Team, subscription, AI, notification and admin schemas."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.schemas.common import Money, ORMModel


class MemberOut(BaseModel):
    id: str
    user_id: str
    name: str
    phone: str | None
    email: str | None
    role: str
    status: str
    joined_at: datetime | None


class MemberIn(BaseModel):
    phone: str | None = None
    email: str | None = None
    role: str = "employee"


class MemberRoleIn(BaseModel):
    role: str


class RoleOut(BaseModel):
    key: str
    label_ar: str
    permissions: list[str]


class RolePermissionsIn(BaseModel):
    permissions: list[str]


class PlanOut(ORMModel):
    id: str
    code: str
    name_ar: str
    price_egp: Money
    duration_days: int
    limits: dict
    features: list
    is_active: bool


class SubscriptionOut(BaseModel):
    plan: PlanOut
    status: str
    started_at: datetime
    expires_at: datetime | None
    is_active: bool
    days_left: int | None
    usage: dict


class NotificationOut(ORMModel):
    id: str
    type: str
    title: str
    body: str
    data: dict
    is_read: bool
    created_at: datetime


class NotificationPreferencesIn(BaseModel):
    disabled_types: list[str] = []


class AIAskIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = None


class AIToolResultOut(BaseModel):
    name: str
    result: dict


class AIAskOut(BaseModel):
    conversation_id: str
    reply: str
    pending_action: dict | None = None
    tool_results: list[dict] = []


class MarketingIn(BaseModel):
    kind: str = "post"
    product_name: str = Field(min_length=1, max_length=200)
    product_details: str = ""
    platform: str = "instagram"
    tone: str = "ودي"
    audience: str = "عملاء مصر"
    length: str = "قصير"
    dialect: str = "مصري"


class AdminLoginIn(BaseModel):
    email: str
    password: str


class PlanIn(BaseModel):
    code: str
    name_ar: str
    price_egp: Decimal = Field(ge=0)
    duration_days: int = 30
    limits: dict = {}
    features: list = []
    is_active: bool = True
    sort_order: int = 0


class ActivateSubscriptionIn(BaseModel):
    plan_code: str
    days: int | None = None
    note: str | None = None


class AIConfigIn(BaseModel):
    provider: str = "none"
    base_url: str | None = None
    model: str | None = None
    api_key: str | None = None
    temperature: float | None = Field(default=0.2, ge=0, le=2)
    max_tokens: int = Field(default=1024, ge=64, le=8192)


class BroadcastIn(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    body: str = ""
