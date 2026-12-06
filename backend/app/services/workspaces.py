"""Workspace lifecycle: creation, seeding, membership and role tuning."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, PermissionDeniedError, QuotaError
from app.core.permissions import (
    ROLE_LABELS_AR,
    ROLE_PERMISSIONS,
    Permission,
    Role,
    permissions_for,
)
from app.core.utils import utcnow
from app.models.enums import MemberStatus
from app.models.finance import ExpenseCategory
from app.models.subscription import Subscription
from app.models.system import NotificationPreference
from app.models.user import RoleDefinition, User, Workspace, WorkspaceMember
from app.services import audit, subscriptions

SYSTEM_EXPENSE_CATEGORIES = [
    "إيجار", "كهرباء", "مياه", "رواتب", "شحن", "تسويق", "صيانة", "مشتريات", "مصاريف أخرى",
]


def seed_roles(session: Session, workspace_id: str) -> None:
    existing = {
        r.key
        for r in session.execute(
            select(RoleDefinition).where(RoleDefinition.workspace_id == workspace_id)
        ).scalars()
    }
    for role in Role:
        if role.value in existing:
            continue
        session.add(
            RoleDefinition(
                workspace_id=workspace_id,
                key=role.value,
                label_ar=ROLE_LABELS_AR[role],
                permissions=sorted(p.value for p in ROLE_PERMISSIONS[role]),
                is_system=True,
            )
        )
    session.flush()


def role_permissions(session: Session, workspace_id: str, role_key: str) -> frozenset[Permission]:
    row = session.execute(
        select(RoleDefinition).where(
            RoleDefinition.workspace_id == workspace_id, RoleDefinition.key == role_key
        )
    ).scalar_one_or_none()
    if row is None:
        return permissions_for(role_key)
    valid = set(Permission)
    return frozenset(Permission(code) for code in (row.permissions or []) if code in valid)


def create_workspace(
    session: Session,
    *,
    owner: User,
    name: str,
    business_type: str = "retail",
    currency: str = "EGP",
    timezone: str = "Africa/Cairo",
) -> Workspace:
    owned = session.execute(
        select(Workspace)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(WorkspaceMember.user_id == owner.id, WorkspaceMember.role == Role.OWNER.value)
    ).scalars().all()
    free_plan = subscriptions.get_plan(session, "free")
    limit = int((free_plan.limits or {}).get("workspaces", 1))
    if len(owned) >= limit:
        raise QuotaError(
            f"خطتك الحالية بتسمح بـ {limit} مساحة عمل. رقّي الخطة عشان تضيف غيرها",
            metric="workspaces",
        )

    workspace = Workspace(
        name=name.strip() or "نشاطي",
        business_type=business_type,
        currency=currency,
        timezone=timezone,
        owner_id=owner.id,
        settings=dict(Workspace.DEFAULT_SETTINGS),
    )
    session.add(workspace)
    session.flush()

    session.add(
        WorkspaceMember(
            workspace_id=workspace.id,
            user_id=owner.id,
            role=Role.OWNER.value,
            status=MemberStatus.ACTIVE.value,
            joined_at=utcnow(),
        )
    )
    seed_roles(session, workspace.id)
    for category in SYSTEM_EXPENSE_CATEGORIES:
        session.add(ExpenseCategory(workspace_id=workspace.id, name=category, is_system=True))
    session.add(
        Subscription(
            workspace_id=workspace.id,
            plan_id=free_plan.id,
            status="active",
            started_at=utcnow(),
            expires_at=utcnow() + timedelta(days=free_plan.duration_days),
        )
    )
    session.add(
        NotificationPreference(workspace_id=workspace.id, user_id=owner.id, disabled_types=[])
    )
    session.flush()
    audit.record(
        session,
        workspace_id=workspace.id,
        user_id=owner.id,
        action="create",
        entity_type="workspace",
        entity_id=workspace.id,
        after={"name": workspace.name},
    )
    return workspace


def list_for_user(session: Session, user_id: str) -> list[tuple[Workspace, WorkspaceMember]]:
    rows = session.execute(
        select(Workspace, WorkspaceMember)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(WorkspaceMember.user_id == user_id, WorkspaceMember.status == MemberStatus.ACTIVE)
        .order_by(Workspace.created_at)
    ).all()
    return [(w, m) for w, m in rows]


def get_membership(session: Session, workspace_id: str, user_id: str) -> WorkspaceMember:
    member = session.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == user_id,
        )
    ).scalar_one_or_none()
    if member is None or member.status != MemberStatus.ACTIVE:
        raise PermissionDeniedError("مالكش وصول لمساحة العمل دي")
    return member


def add_member(
    session: Session, workspace_id: str, *, phone: str | None, email: str | None,
    role: str, invited_by: str,
) -> WorkspaceMember:
    if Role(role) is Role.OWNER:
        raise PermissionDeniedError("مالك المساحة واحد بس ومينفعش يتضاف من هنا")
    subscriptions.ensure_active(session, workspace_id)
    subscriptions.check_limit(session, workspace_id, "members")

    query = select(User)
    if phone:
        query = query.where(User.phone == phone)
    elif email:
        query = query.where(User.email == email)
    else:
        raise ConflictError("اكتب رقم الموبايل أو الإيميل")
    user = session.execute(query).scalar_one_or_none()
    if user is None:
        raise NotFoundError("مفيش مستخدم مسجل بالبيانات دي. لازم يعمل حساب الأول")

    exists = session.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == user.id
        )
    ).scalar_one_or_none()
    if exists:
        raise ConflictError("العضو ده موجود بالفعل في المساحة")

    member = WorkspaceMember(
        workspace_id=workspace_id,
        user_id=user.id,
        role=Role(role).value,
        status=MemberStatus.ACTIVE.value,
        invited_by=invited_by,
        joined_at=utcnow(),
    )
    session.add(member)
    session.flush()
    audit.record(
        session, workspace_id=workspace_id, user_id=invited_by, action="create",
        entity_type="member", entity_id=member.id, after={"user_id": user.id, "role": member.role},
    )
    return member


def change_member_role(
    session: Session, workspace_id: str, member_id: str, role: str, actor_id: str
) -> WorkspaceMember:
    member = session.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.id == member_id, WorkspaceMember.workspace_id == workspace_id
        )
    ).scalar_one_or_none()
    if member is None:
        raise NotFoundError()
    if member.role == Role.OWNER.value:
        raise PermissionDeniedError("مالك المساحة ماينفعش يتغير دوره")
    if Role(role) is Role.OWNER:
        raise PermissionDeniedError("نقل الملكية مش من هنا")
    before = {"role": member.role}
    member.role = Role(role).value
    session.flush()
    audit.record(
        session, workspace_id=workspace_id, user_id=actor_id, action="update",
        entity_type="member", entity_id=member.id, before=before, after={"role": member.role},
    )
    return member


def remove_member(session: Session, workspace_id: str, member_id: str, actor_id: str) -> None:
    member = session.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.id == member_id, WorkspaceMember.workspace_id == workspace_id
        )
    ).scalar_one_or_none()
    if member is None:
        raise NotFoundError()
    if member.role == Role.OWNER.value:
        raise PermissionDeniedError("مالك المساحة ماينفعش يتشال")
    session.delete(member)
    session.flush()
    audit.record(
        session, workspace_id=workspace_id, user_id=actor_id, action="delete",
        entity_type="member", entity_id=member_id, before={"user_id": member.user_id},
    )


def update_role_permissions(
    session: Session, workspace_id: str, role_key: str, permissions: list[str], actor_id: str
) -> RoleDefinition:
    if role_key == Role.OWNER.value:
        raise PermissionDeniedError("صلاحيات المالك ثابتة بالكامل")
    valid = {p.value for p in Permission}
    clean = sorted({p for p in permissions if p in valid})
    row = session.execute(
        select(RoleDefinition).where(
            RoleDefinition.workspace_id == workspace_id, RoleDefinition.key == role_key
        )
    ).scalar_one_or_none()
    if row is None:
        raise NotFoundError("الدور غير موجود")
    before = list(row.permissions or [])
    row.permissions = clean
    session.flush()
    audit.record(
        session, workspace_id=workspace_id, user_id=actor_id, action="update",
        entity_type="role", entity_id=row.id, before={"permissions": before},
        after={"permissions": clean},
    )
    return row


def update_workspace(session: Session, workspace: Workspace, actor_id: str, **values) -> Workspace:
    allowed = {"name", "business_type", "currency", "timezone", "logo_url", "settings"}
    changed_before, changed_after = {}, {}
    for key, value in values.items():
        if key not in allowed or value is None:
            continue
        if key == "settings":
            merged = dict(workspace.settings or {})
            merged.update(value)
            value = merged
        changed_before[key] = getattr(workspace, key)
        changed_after[key] = value
        setattr(workspace, key, value)
    session.flush()
    audit.record(
        session, workspace_id=workspace.id, user_id=actor_id, action="update",
        entity_type="workspace", entity_id=workspace.id,
        before=changed_before, after=changed_after,
    )
    return workspace
