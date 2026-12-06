"""FastAPI dependencies: session unit-of-work, auth, tenant context, RBAC."""
from __future__ import annotations

from typing import Iterator

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import AuthError, PermissionDeniedError
from app.core.permissions import Permission
from app.core.security import AUD_ADMIN, AUD_APP
from app.database.session import get_session_factory
from app.models.user import User
from app.services import auth as auth_service
from app.services import workspaces as workspace_service
from app.services.context import Ctx

bearer_scheme = HTTPBearer(auto_error=False)


def get_session() -> Iterator[Session]:
    """One transaction per request: commit on success, roll back on error."""
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _token(credentials: HTTPAuthorizationCredentials | None) -> str:
    if credentials is None or not credentials.credentials:
        raise AuthError("محتاج تسجيل دخول")
    return credentials.credentials


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session: Session = Depends(get_session),
) -> User:
    return auth_service.user_from_access_token(session, _token(credentials))


def get_ctx(
    request: Request,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
) -> Ctx:
    """Resolves the workspace from X-Workspace-Id (or the user's first one).

    Membership and role permissions are always read from the database, never
    from the client.
    """
    memberships = workspace_service.list_for_user(session, user.id)
    if not memberships:
        raise PermissionDeniedError("مفيش مساحة عمل مرتبطة بحسابك")
    requested = request.headers.get("x-workspace-id") or request.query_params.get("workspace_id")
    chosen = None
    if requested:
        chosen = next((m for m in memberships if m[0].id == requested), None)
        if chosen is None:
            raise PermissionDeniedError("مالكش وصول لمساحة العمل دي")
    else:
        chosen = memberships[0]
    workspace, member = chosen
    permissions = workspace_service.role_permissions(session, workspace.id, member.role)
    return Ctx(session=session, user=user, workspace=workspace, member=member, permissions=permissions)


def require(permission: Permission):
    def _dependency(ctx: Ctx = Depends(get_ctx)) -> Ctx:
        if not ctx.can(permission):
            raise PermissionDeniedError(
                f"العملية دي محتاجة صلاحية {permission.value}"
            )
        return ctx

    return _dependency


def admin_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session: Session = Depends(get_session),
) -> User:
    from app.core.security import decode_token

    token = _token(credentials)
    payload = decode_token(token, expected_type="access", audience=AUD_ADMIN)
    user = session.get(User, payload.get("sub"))
    if user is None or not user.is_active or not user.is_platform_admin:
        raise PermissionDeniedError("الوصول للوحة الإدارة للمدير المسؤول فقط")
    return user
