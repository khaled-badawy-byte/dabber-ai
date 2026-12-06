"""Platform admin dashboard API — its own auth audience, never a hidden URL."""
from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.ai import config as ai_config
from app.api.deps import admin_user, client_ip, get_session
from app.core.errors import AuthError, ConflictError, NotFoundError
from app.core.security import AUD_ADMIN, create_access_token, verify_password
from app.core.utils import utcnow
from app.models.ai import AIUsageCounter
from app.models.enums import SubscriptionStatus
from app.models.sales import Sale
from app.models.subscription import Subscription, SubscriptionPlan
from app.models.system import AuditLog, ErrorLog, Notification
from app.models.user import User, Workspace, WorkspaceMember
from app.schemas.platform import (
    AIConfigIn,
    ActivateSubscriptionIn,
    AdminLoginIn,
    BroadcastIn,
    PlanIn,
)
from app.services import audit, subscriptions

router = APIRouter(prefix="/admin", tags=["admin"])


@router.post("/auth/login")
def admin_login(payload: AdminLoginIn, request: Request, session: Session = Depends(get_session)) -> dict:
    user = session.execute(
        select(User).where(User.email == payload.email.lower())
    ).scalar_one_or_none()
    if user is None or not user.is_platform_admin or not verify_password(payload.password, user.password_hash):
        raise AuthError("بيانات دخول الإدارة غير صحيحة")
    if not user.is_active:
        raise AuthError("الحساب موقوف")
    token = create_access_token(user.id, token_version=user.token_version, audience=AUD_ADMIN)
    audit.record(
        session, workspace_id=None, user_id=user.id, action="login",
        entity_type="admin", entity_id=user.id, ip=client_ip(request),
    )
    return {"access_token": token, "token_type": "bearer", "admin": {"id": user.id, "email": user.email}}


@router.get("/overview")
def overview(session: Session = Depends(get_session), _: User = Depends(admin_user)) -> dict:
    total_users = session.execute(select(func.count()).select_from(User)).scalar_one()
    total_workspaces = session.execute(select(func.count()).select_from(Workspace)).scalar_one()
    active_subs = session.execute(
        select(func.count()).select_from(Subscription).where(
            Subscription.status == SubscriptionStatus.ACTIVE.value
        )
    ).scalar_one()
    expired_subs = session.execute(
        select(func.count()).select_from(Subscription).where(
            Subscription.status == SubscriptionStatus.EXPIRED.value
        )
    ).scalar_one()
    sales_total = session.execute(
        select(func.coalesce(func.sum(Sale.total), 0))
    ).scalar_one()
    ai_requests = session.execute(
        select(func.coalesce(func.sum(AIUsageCounter.requests), 0))
    ).scalar_one()
    ai_tokens = session.execute(
        select(func.coalesce(func.sum(AIUsageCounter.tokens_in + AIUsageCounter.tokens_out), 0))
    ).scalar_one()
    plans = session.execute(
        select(SubscriptionPlan.code, func.count(Subscription.id))
        .join(Subscription, Subscription.plan_id == SubscriptionPlan.id, isouter=True)
        .group_by(SubscriptionPlan.code)
    ).all()
    return {
        "users": total_users,
        "workspaces": total_workspaces,
        "subscriptions_active": active_subs,
        "subscriptions_expired": expired_subs,
        "sales_total": str(sales_total),
        "ai_requests": int(ai_requests),
        "ai_tokens": int(ai_tokens),
        "plans_usage": {code: int(count) for code, count in plans},
        "ai_enabled": ai_config.load_config(session).enabled,
    }


@router.get("/users")
def list_users(
    q: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
    _: User = Depends(admin_user),
) -> dict:
    stmt = select(User)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(User.email.ilike(like), User.phone.ilike(like), User.full_name.ilike(like)))
    rows = session.execute(stmt.order_by(User.created_at.desc()).limit(limit).offset(offset)).scalars().all()
    total = session.execute(select(func.count()).select_from(User)).scalar_one()
    return {
        "items": [
            {
                "id": u.id, "full_name": u.full_name, "email": u.email, "phone": u.phone,
                "telegram_id": u.telegram_id, "is_active": u.is_active,
                "is_platform_admin": u.is_platform_admin, "created_at": u.created_at,
            }
            for u in rows
        ],
        "total": total,
    }


@router.patch("/users/{user_id}")
def set_user_active(
    user_id: str, is_active: bool,
    session: Session = Depends(get_session), admin: User = Depends(admin_user),
) -> dict:
    user = session.get(User, user_id)
    if user is None:
        raise NotFoundError("المستخدم غير موجود")
    if user.id == admin.id and not is_active:
        raise ConflictError("مش ممكن توقف حسابك انت")
    user.is_active = is_active
    if not is_active:
        user.token_version += 1
    session.flush()
    audit.record(
        session, workspace_id=None, user_id=admin.id, action="update",
        entity_type="user", entity_id=user.id, after={"is_active": is_active},
    )
    return {"ok": True, "is_active": user.is_active}


@router.get("/workspaces")
def list_workspaces(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
    _: User = Depends(admin_user),
) -> dict:
    rows = session.execute(
        select(Workspace, WorkspaceMember.role)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(WorkspaceMember.role == "owner")
        .order_by(Workspace.created_at.desc()).limit(limit).offset(offset)
    ).all()
    out = []
    for workspace, role in rows:
        sub = session.execute(
            select(Subscription).where(Subscription.workspace_id == workspace.id)
            .order_by(Subscription.created_at.desc()).limit(1)
        ).scalar_one_or_none()
        plan = session.get(SubscriptionPlan, sub.plan_id) if sub else None
        out.append({
            "id": workspace.id, "name": workspace.name, "owner_id": workspace.owner_id,
            "is_active": workspace.is_active, "created_at": workspace.created_at,
            "plan": plan.code if plan else None,
            "subscription_status": sub.status if sub else None,
            "expires_at": sub.expires_at if sub else None,
        })
    total = session.execute(select(func.count()).select_from(Workspace)).scalar_one()
    return {"items": out, "total": total}


@router.patch("/workspaces/{workspace_id}")
def set_workspace_active(
    workspace_id: str, is_active: bool,
    session: Session = Depends(get_session), admin: User = Depends(admin_user),
) -> dict:
    workspace = session.get(Workspace, workspace_id)
    if workspace is None:
        raise NotFoundError("المساحة غير موجودة")
    workspace.is_active = is_active
    session.flush()
    audit.record(
        session, workspace_id=workspace.id, user_id=admin.id, action="update",
        entity_type="workspace", entity_id=workspace.id, after={"is_active": is_active},
    )
    return {"ok": True, "is_active": workspace.is_active}


@router.get("/plans")
def list_plans(session: Session = Depends(get_session), _: User = Depends(admin_user)) -> dict:
    plans = session.execute(select(SubscriptionPlan).order_by(SubscriptionPlan.sort_order)).scalars().all()
    return {
        "items": [
            {
                "id": p.id, "code": p.code, "name_ar": p.name_ar, "price_egp": str(p.price_egp),
                "duration_days": p.duration_days, "limits": p.limits, "features": p.features,
                "is_active": p.is_active, "sort_order": p.sort_order,
            }
            for p in plans
        ]
    }


@router.post("/plans")
def create_plan(
    payload: PlanIn, session: Session = Depends(get_session), admin: User = Depends(admin_user)
) -> dict:
    if session.execute(select(SubscriptionPlan).where(SubscriptionPlan.code == payload.code)).scalar_one_or_none():
        raise ConflictError("كود الخطة مستخدم بالفعل")
    plan = SubscriptionPlan(
        code=payload.code, name_ar=payload.name_ar, price_egp=payload.price_egp,
        duration_days=payload.duration_days, limits=payload.limits,
        features=payload.features, is_active=payload.is_active, sort_order=payload.sort_order,
    )
    session.add(plan)
    session.flush()
    audit.record(
        session, workspace_id=None, user_id=admin.id, action="create",
        entity_type="plan", entity_id=plan.id, after={"code": plan.code},
    )
    return {"id": plan.id, "code": plan.code}


@router.patch("/plans/{plan_id}")
def update_plan(
    plan_id: str, payload: PlanIn,
    session: Session = Depends(get_session), admin: User = Depends(admin_user),
) -> dict:
    plan = session.get(SubscriptionPlan, plan_id)
    if plan is None:
        raise NotFoundError("الخطة غير موجودة")
    plan.name_ar = payload.name_ar
    plan.price_egp = payload.price_egp
    plan.duration_days = payload.duration_days
    plan.limits = payload.limits
    plan.features = payload.features
    plan.is_active = payload.is_active
    plan.sort_order = payload.sort_order
    session.flush()
    audit.record(
        session, workspace_id=None, user_id=admin.id, action="update",
        entity_type="plan", entity_id=plan.id, after={"code": plan.code},
    )
    return {"ok": True}


@router.get("/subscriptions")
def list_subscriptions(
    session: Session = Depends(get_session), _: User = Depends(admin_user)
) -> dict:
    rows = session.execute(
        select(Subscription, SubscriptionPlan.code).join(
            SubscriptionPlan, SubscriptionPlan.id == Subscription.plan_id
        ).order_by(Subscription.created_at.desc()).limit(200)
    ).all()
    return {
        "items": [
            {
                "id": s.id, "workspace_id": s.workspace_id, "plan": code, "status": s.status,
                "started_at": s.started_at, "expires_at": s.expires_at, "notes": s.notes,
            }
            for s, code in rows
        ]
    }


@router.post("/subscriptions/{workspace_id}/activate")
def activate_subscription(
    workspace_id: str, payload: ActivateSubscriptionIn,
    session: Session = Depends(get_session), admin: User = Depends(admin_user),
) -> dict:
    workspace = session.get(Workspace, workspace_id)
    if workspace is None:
        raise NotFoundError("المساحة غير موجودة")
    sub = subscriptions.activate_plan(
        session, workspace_id, payload.plan_code, days=payload.days,
        activated_by=admin.id, note=payload.note,
    )
    audit.record(
        session, workspace_id=workspace_id, user_id=admin.id, action="update",
        entity_type="subscription", entity_id=sub.id,
        after={"plan": payload.plan_code, "expires_at": sub.expires_at},
    )
    return {"ok": True, "status": sub.status, "expires_at": sub.expires_at}


@router.get("/errors")
def list_errors(
    limit: int = Query(default=50, ge=1, le=200),
    session: Session = Depends(get_session), _: User = Depends(admin_user),
) -> dict:
    rows = session.execute(
        select(ErrorLog).order_by(ErrorLog.created_at.desc()).limit(limit)
    ).scalars().all()
    return {
        "items": [
            {"id": e.id, "source": e.source, "message": e.message, "path": e.path,
             "created_at": e.created_at}
            for e in rows
        ]
    }


@router.get("/ai-config")
def get_ai_config(session: Session = Depends(get_session), _: User = Depends(admin_user)) -> dict:
    return ai_config.masked_config(session)


@router.put("/ai-config")
def set_ai_config(
    payload: AIConfigIn, session: Session = Depends(get_session), admin: User = Depends(admin_user)
) -> dict:
    ai_config.save_config(
        session, provider=payload.provider, base_url=payload.base_url, model=payload.model,
        api_key=payload.api_key, temperature=payload.temperature, max_tokens=payload.max_tokens,
    )
    audit.record(
        session, workspace_id=None, user_id=admin.id, action="update",
        entity_type="ai_config", entity_id=None, after={"provider": payload.provider,
                                                         "model": payload.model},
    )
    return ai_config.masked_config(session)


@router.get("/ai-usage")
def ai_usage(
    days: int = Query(default=30, ge=1, le=365),
    session: Session = Depends(get_session), _: User = Depends(admin_user),
) -> dict:
    since = utcnow() - timedelta(days=days)
    rows = session.execute(
        select(
            AIUsageCounter.provider, AIUsageCounter.model,
            func.sum(AIUsageCounter.requests), func.sum(AIUsageCounter.tokens_in),
            func.sum(AIUsageCounter.tokens_out),
        )
        .where(AIUsageCounter.at >= since)
        .group_by(AIUsageCounter.provider, AIUsageCounter.model)
    ).all()
    return {
        "items": [
            {"provider": provider, "model": model, "requests": int(requests),
             "tokens_in": int(tokens_in or 0), "tokens_out": int(tokens_out or 0)}
            for provider, model, requests, tokens_in, tokens_out in rows
        ]
    }


@router.post("/notifications")
def broadcast(
    payload: BroadcastIn, session: Session = Depends(get_session), admin: User = Depends(admin_user)
) -> dict:
    workspaces = session.execute(select(Workspace).where(Workspace.is_active.is_(True))).scalars().all()
    created = 0
    for workspace in workspaces:
        session.add(
            Notification(
                workspace_id=workspace.id, type="system", title=payload.title,
                body=payload.body, data={"broadcast_by": admin.id},
            )
        )
        created += 1
    session.flush()
    audit.record(
        session, workspace_id=None, user_id=admin.id, action="create",
        entity_type="broadcast", entity_id=None, after={"count": created},
    )
    return {"ok": True, "sent": created}


@router.get("/audit")
def audit_log(
    limit: int = Query(default=100, ge=1, le=500),
    session: Session = Depends(get_session), _: User = Depends(admin_user),
) -> dict:
    rows = session.execute(
        select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
    ).scalars().all()
    return {
        "items": [
            {"id": a.id, "workspace_id": a.workspace_id, "user_id": a.user_id,
             "action": a.action, "entity_type": a.entity_type, "entity_id": a.entity_id,
             "created_at": a.created_at}
            for a in rows
        ]
    }
