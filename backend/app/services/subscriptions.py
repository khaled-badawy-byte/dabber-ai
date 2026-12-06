"""Plans, usage metering and limit enforcement."""
from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
from typing import Iterable

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, PaymentNotConfiguredError, QuotaError
from app.core.utils import utcnow
from app.models.catalog import Product
from app.models.enums import SubscriptionStatus
from app.models.sales import Sale
from app.models.subscription import Subscription, SubscriptionPlan, UsageRecord
from app.models.user import WorkspaceMember

PLAN_DEFINITIONS: list[dict] = [
    {
        "code": "free",
        "name_ar": "المجانية",
        "price_egp": Decimal("0.00"),
        "duration_days": 3650,
        "sort_order": 1,
        "limits": {
            "workspaces": 1,
            "products": 50,
            "sales_per_month": 100,
            "members": 1,
            "customers": 200,
            "orders": 200,
            "ai_requests_per_month": 20,
        },
        "features": [
            "مساحة عمل واحدة",
            "حتى 50 منتج",
            "حتى 100 عملية بيع شهريًا",
            "التقارير الأساسية",
        ],
    },
    {
        "code": "pro",
        "name_ar": "برو",
        "price_egp": Decimal("149.00"),
        "duration_days": 30,
        "sort_order": 2,
        "limits": {
            "workspaces": 2,
            "products": 1000,
            "sales_per_month": 5000,
            "members": 3,
            "customers": 5000,
            "orders": 5000,
            "ai_requests_per_month": 1000,
        },
        "features": [
            "حتى 1000 منتج",
            "تقارير متقدمة",
            "مساعد الذكاء الاصطناعي",
            "تصدير الملفات",
        ],
    },
    {
        "code": "business",
        "name_ar": "بزنس",
        "price_egp": Decimal("299.00"),
        "duration_days": 30,
        "sort_order": 3,
        "limits": {
            "workspaces": 5,
            "products": 10000,
            "sales_per_month": 50000,
            "members": 10,
            "customers": 100000,
            "orders": 100000,
            "ai_requests_per_month": 5000,
        },
        "features": [
            "عدة أعضاء وصلاحيات متقدمة",
            "كل مميزات برو",
            "مزايا إدارية إضافية",
        ],
    },
]

LIMIT_LABELS = {
    "workspaces": "عدد مساحات العمل",
    "products": "عدد المنتجات",
    "sales_per_month": "عمليات البيع شهريًا",
    "members": "عدد أعضاء الفريق",
    "customers": "عدد العملاء",
    "orders": "عدد الطلبات",
    "ai_requests_per_month": "طلبات الذكاء الاصطناعي شهريًا",
}


def seed_plans(session: Session) -> list[SubscriptionPlan]:
    """Idempotent: create plans, keep admin-edited prices/limits untouched."""
    existing = {p.code: p for p in session.execute(select(SubscriptionPlan)).scalars().all()}
    for definition in PLAN_DEFINITIONS:
        plan = existing.get(definition["code"])
        if plan is None:
            session.add(
                SubscriptionPlan(
                    code=definition["code"],
                    name_ar=definition["name_ar"],
                    price_egp=definition["price_egp"],
                    duration_days=definition["duration_days"],
                    limits=definition["limits"],
                    features=definition["features"],
                    sort_order=definition["sort_order"],
                )
            )
    session.flush()
    return session.execute(select(SubscriptionPlan).order_by(SubscriptionPlan.sort_order)).scalars().all()


def get_plan(session: Session, code: str) -> SubscriptionPlan:
    plan = session.execute(
        select(SubscriptionPlan).where(SubscriptionPlan.code == code)
    ).scalar_one_or_none()
    if plan is None:
        raise NotFoundError("الخطة غير موجودة")
    return plan


def active_subscription(session: Session, workspace_id: str) -> Subscription:
    sub = session.execute(
        select(Subscription)
        .where(Subscription.workspace_id == workspace_id)
        .order_by(Subscription.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    if sub is None:
        raise NotFoundError("مفيش اشتراك للمساحة دي")
    return sub


def current_plan(session: Session, workspace_id: str) -> SubscriptionPlan:
    sub = active_subscription(session, workspace_id)
    return session.execute(
        select(SubscriptionPlan).where(SubscriptionPlan.id == sub.plan_id)
    ).scalar_one()


def is_active(sub: Subscription) -> bool:
    if sub.status != SubscriptionStatus.ACTIVE:
        return False
    if sub.expires_at is not None and sub.expires_at < utcnow():
        return False
    return True


def ensure_active(session: Session, workspace_id: str) -> Subscription:
    sub = active_subscription(session, workspace_id)
    if not is_active(sub):
        raise QuotaError(
            "الاشتراك منتهي. جدّد الخطة عشان تقدر تعدّل بياناتك (القراءة شغالة عادي)",
            reason="subscription_expired",
        )
    return sub


def refresh_status(session: Session, workspace_id: str) -> Subscription:
    sub = active_subscription(session, workspace_id)
    if sub.status == SubscriptionStatus.ACTIVE and sub.expires_at and sub.expires_at < utcnow():
        sub.status = SubscriptionStatus.EXPIRED
        session.flush()
    return sub


def expire_due_subscriptions(session: Session) -> int:
    due = session.execute(
        select(Subscription).where(
            Subscription.status == SubscriptionStatus.ACTIVE,
            Subscription.expires_at.is_not(None),
            Subscription.expires_at < utcnow(),
        )
    ).scalars().all()
    for sub in due:
        sub.status = SubscriptionStatus.EXPIRED
    session.flush()
    return len(due)


def activate_plan(
    session: Session,
    workspace_id: str,
    plan_code: str,
    *,
    days: int | None = None,
    activated_by: str | None = None,
    note: str | None = None,
) -> Subscription:
    """Manual admin activation. Online payment is NOT wired (see payments service)."""
    plan = get_plan(session, plan_code)
    now = utcnow()
    sub = active_subscription(session, workspace_id)
    sub.plan_id = plan.id
    sub.status = SubscriptionStatus.ACTIVE
    sub.started_at = now
    sub.expires_at = now + timedelta(days=days or plan.duration_days)
    sub.activated_by = activated_by
    sub.notes = note
    session.flush()
    return sub


def _period() -> tuple[datetime, datetime]:
    now = utcnow()
    start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    end = (start + timedelta(days=32)).replace(day=1)
    return start, end


def usage_for(session: Session, workspace_id: str, metric: str) -> int:
    start, _ = _period()
    row = session.execute(
        select(UsageRecord).where(
            UsageRecord.workspace_id == workspace_id,
            UsageRecord.metric == metric,
            UsageRecord.period_start == start,
        )
    ).scalar_one_or_none()
    return row.count if row else 0


def increment_usage(session: Session, workspace_id: str, metric: str, amount: int = 1) -> int:
    start, end = _period()
    row = session.execute(
        select(UsageRecord).where(
            UsageRecord.workspace_id == workspace_id,
            UsageRecord.metric == metric,
            UsageRecord.period_start == start,
        )
    ).scalar_one_or_none()
    if row is None:
        row = UsageRecord(
            workspace_id=workspace_id, metric=metric, period_start=start, period_end=end, count=0
        )
        session.add(row)
        session.flush()
    row.count += amount
    session.flush()
    return row.count


def _count_rows(session: Session, workspace_id: str, metric: str) -> int:
    if metric == "products":
        return int(
            session.execute(
                select(func.count())
                .select_from(Product)
                .where(Product.workspace_id == workspace_id, Product.deleted_at.is_(None))
            ).scalar_one()
        )
    if metric == "members":
        return int(
            session.execute(
                select(func.count())
                .select_from(WorkspaceMember)
                .where(WorkspaceMember.workspace_id == workspace_id)
            ).scalar_one()
        )
    if metric == "customers":
        from app.models.crm import Customer

        return int(
            session.execute(
                select(func.count())
                .select_from(Customer)
                .where(Customer.workspace_id == workspace_id, Customer.deleted_at.is_(None))
            ).scalar_one()
        )
    if metric == "orders":
        from app.models.orders import Order

        return int(
            session.execute(
                select(func.count())
                .select_from(Order)
                .where(Order.workspace_id == workspace_id)
            ).scalar_one()
        )
    if metric == "sales_per_month":
        return usage_for(session, workspace_id, "sales_per_month")
    return 0


def check_limit(session: Session, workspace_id: str, metric: str, *, increment: int = 1) -> None:
    plan = current_plan(session, workspace_id)
    limit = (plan.limits or {}).get(metric)
    if limit is None:
        return
    used = _count_rows(session, workspace_id, metric)
    if used + increment > int(limit):
        raise QuotaError(
            f"وصلت لحد {LIMIT_LABELS.get(metric, metric)} في خطة {plan.name_ar} ({limit}). "
            "رقّي الخطة عشان تكمل",
            metric=metric,
            limit=int(limit),
            used=used,
            plan=plan.code,
        )


def usage_summary(session: Session, workspace_id: str) -> dict:
    plan = current_plan(session, workspace_id)
    limits = plan.limits or {}
    out = {}
    for metric, limit in limits.items():
        out[metric] = {
            "used": _count_rows(session, workspace_id, metric),
            "limit": int(limit),
            "label": LIMIT_LABELS.get(metric, metric),
        }
    return {"plan": plan.code, "plan_name": plan.name_ar, "limits": out}


def start_checkout(*_: object, **__: object):
    """Payment provider interface placeholder that refuses to lie.

    No Egyptian gateway is configured in this build, so nothing can be charged.
    Implement `PaymentProvider.create_checkout()` and wire it here when the
    merchant account and keys exist.
    """
    raise PaymentNotConfiguredError(
        "الدفع الإلكتروني غير مفعّل. الترقية بيد الإدارة حاليًا من لوحة الإدارة"
    )
