"""Workspace listing, creation, settings and plan usage."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import get_ctx, get_session, require
from app.core.permissions import Permission
from app.schemas.auth import MembershipOut, WorkspaceCreateIn, WorkspaceOut, WorkspaceUpdateIn
from app.services import subscriptions, workspaces
from app.services.context import Ctx

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.get("", response_model=list[MembershipOut])
def list_workspaces(ctx: Ctx = Depends(get_ctx), session=Depends(get_session)):
    memberships = workspaces.list_for_user(session, ctx.user_id)
    return [
        MembershipOut(
            workspace=WorkspaceOut.model_validate(ws),
            role=member.role,
            permissions=sorted(p.value for p in workspaces.role_permissions(session, ws.id, member.role)),
        )
        for ws, member in memberships
    ]


@router.post("", response_model=WorkspaceOut, status_code=201)
def create_workspace(
    payload: WorkspaceCreateIn,
    ctx: Ctx = Depends(get_ctx),
    session=Depends(get_session),
):
    workspace = workspaces.create_workspace(
        session,
        owner=ctx.user,
        name=payload.name,
        business_type=payload.business_type,
        currency=payload.currency,
        timezone=payload.timezone,
    )
    return WorkspaceOut.model_validate(workspace)


@router.get("/current", response_model=WorkspaceOut)
def current(ctx: Ctx = Depends(get_ctx)):
    return WorkspaceOut.model_validate(ctx.workspace)


@router.patch("/current", response_model=WorkspaceOut)
def update_current(
    payload: WorkspaceUpdateIn,
    ctx: Ctx = Depends(require(Permission.SETTINGS_MANAGE)),
):
    workspace = workspaces.update_workspace(
        ctx.session, ctx.workspace, ctx.user_id, **payload.model_dump(exclude_unset=True)
    )
    return WorkspaceOut.model_validate(workspace)


@router.get("/current/usage")
def usage(ctx: Ctx = Depends(get_ctx)) -> dict:
    summary = subscriptions.usage_summary(ctx.session, ctx.workspace_id)
    sub = subscriptions.refresh_status(ctx.session, ctx.workspace_id)
    plan = subscriptions.current_plan(ctx.session, ctx.workspace_id)
    return {
        **summary,
        "status": sub.status,
        "expires_at": sub.expires_at,
        "price_egp": str(plan.price_egp),
        "online_payment_enabled": False,
    }
