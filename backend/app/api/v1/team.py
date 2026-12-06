"""Team management and role permissions."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select

from app.api.deps import get_ctx, require
from app.core.errors import NotFoundError
from app.core.permissions import Permission, Role
from app.models.user import RoleDefinition, WorkspaceMember
from app.schemas.platform import MemberIn, MemberOut, MemberRoleIn, RoleOut, RolePermissionsIn
from app.services import workspaces
from app.services.context import Ctx

router = APIRouter(prefix="/team", tags=["team"])


def _member_out(member: WorkspaceMember) -> MemberOut:
    user = member.user
    return MemberOut(
        id=member.id,
        user_id=member.user_id,
        name=user.full_name if user else "",
        phone=user.phone if user else None,
        email=user.email if user else None,
        role=member.role,
        status=member.status,
        joined_at=member.joined_at,
    )


@router.get("", response_model=list[MemberOut])
def list_members(ctx: Ctx = Depends(require(Permission.TEAM_READ))):
    members = ctx.session.execute(
        select(WorkspaceMember).where(WorkspaceMember.workspace_id == ctx.workspace_id)
    ).scalars().all()
    return [_member_out(m) for m in members]


@router.post("", response_model=MemberOut, status_code=201)
def add_member(payload: MemberIn, ctx: Ctx = Depends(require(Permission.TEAM_MANAGE))):
    member = workspaces.add_member(
        ctx.session, ctx.workspace_id, phone=payload.phone, email=payload.email,
        role=payload.role, invited_by=ctx.user_id,
    )
    return _member_out(member)


@router.patch("/{member_id}", response_model=MemberOut)
def change_role(
    member_id: str, payload: MemberRoleIn,
    ctx: Ctx = Depends(require(Permission.TEAM_MANAGE)),
):
    member = workspaces.change_member_role(
        ctx.session, ctx.workspace_id, member_id, payload.role, ctx.user_id
    )
    return _member_out(member)


@router.delete("/{member_id}")
def remove_member(member_id: str, ctx: Ctx = Depends(require(Permission.TEAM_MANAGE))) -> dict:
    workspaces.remove_member(ctx.session, ctx.workspace_id, member_id, ctx.user_id)
    return {"ok": True}


@router.get("/roles", response_model=list[RoleOut])
def list_roles(ctx: Ctx = Depends(require(Permission.TEAM_READ))):
    rows = ctx.session.execute(
        select(RoleDefinition).where(RoleDefinition.workspace_id == ctx.workspace_id)
    ).scalars().all()
    if not rows:
        workspaces.seed_roles(ctx.session, ctx.workspace_id)
        rows = ctx.session.execute(
            select(RoleDefinition).where(RoleDefinition.workspace_id == ctx.workspace_id)
        ).scalars().all()
    return [
        RoleOut(key=r.key, label_ar=r.label_ar, permissions=sorted(r.permissions or []))
        for r in rows
    ]


@router.patch("/roles/{role_key}", response_model=RoleOut)
def update_role(
    role_key: str, payload: RolePermissionsIn,
    ctx: Ctx = Depends(require(Permission.TEAM_MANAGE)),
):
    row = workspaces.update_role_permissions(
        ctx.session, ctx.workspace_id, role_key, payload.permissions, ctx.user_id
    )
    return RoleOut(key=row.key, label_ar=row.label_ar, permissions=sorted(row.permissions or []))


@router.get("/permissions")
def list_permissions(ctx: Ctx = Depends(require(Permission.TEAM_READ))) -> dict:
    return {
        "permissions": [p.value for p in Permission],
        "roles": [r.value for r in Role],
    }
