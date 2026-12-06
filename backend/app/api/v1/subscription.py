"""Plans, current subscription and the (deliberately disabled) checkout."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select

from app.api.deps import get_ctx
from app.core.utils import utcnow
from app.models.subscription import SubscriptionPlan
from app.schemas.platform import PlanOut, SubscriptionOut
from app.services import subscriptions
from app.services.context import Ctx

router = APIRouter(tags=["subscription"])


@router.get("/plans", response_model=list[PlanOut])
def list_plans(ctx: Ctx = Depends(get_ctx)):
    plans = ctx.session.execute(
        select(SubscriptionPlan).where(SubscriptionPlan.is_active.is_(True))
        .order_by(SubscriptionPlan.sort_order)
    ).scalars().all()
    return [PlanOut.model_validate(p) for p in plans]


@router.get("/subscription", response_model=SubscriptionOut)
def current_subscription(ctx: Ctx = Depends(get_ctx)):
    sub = subscriptions.refresh_status(ctx.session, ctx.workspace_id)
    plan = subscriptions.current_plan(ctx.session, ctx.workspace_id)
    days_left = None
    if sub.expires_at:
        days_left = max((sub.expires_at - utcnow()).days, 0)
    return SubscriptionOut(
        plan=PlanOut.model_validate(plan),
        status=sub.status,
        started_at=sub.started_at,
        expires_at=sub.expires_at,
        is_active=subscriptions.is_active(sub),
        days_left=days_left,
        usage=subscriptions.usage_summary(ctx.session, ctx.workspace_id)["limits"],
    )


@router.post("/subscription/upgrade")
def upgrade(ctx: Ctx = Depends(get_ctx)) -> dict:
    """No payment provider is configured, so this refuses instead of pretending."""
    subscriptions.start_checkout(workspace_id=ctx.workspace_id)
    return {"ok": False}  # unreachable: start_checkout always raises
