"""Registration, login (password + Telegram initData), session refresh."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import client_ip, current_user, get_session
from app.core.config import settings
from app.core.errors import RateLimitError
from app.core.rate_limit import InMemoryRateLimiter
from app.core.google_auth import verify_credential
from app.core.telegram_auth import verify_init_data
from app.models.user import User
from app.schemas.auth import (
    AuthOut,
    GoogleLoginIn,
    LoginIn,
    MembershipOut,
    RefreshIn,
    RegisterIn,
    TelegramLoginIn,
    TokenOut,
    UserOut,
    WorkspaceOut,
)
from app.services import auth as auth_service
from app.services import audit, workspaces

router = APIRouter(prefix="/auth", tags=["auth"])
_login_limiter = InMemoryRateLimiter(limit=settings.login_rate_limit, window_seconds=300)


def _auth_payload(user: User, workspace, tokens: dict, session: Session) -> AuthOut:
    permissions: list[str] = []
    role = None
    if workspace is not None:
        member = workspaces.get_membership(session, workspace.id, user.id)
        role = member.role
        permissions = sorted(
            p.value for p in workspaces.role_permissions(session, workspace.id, member.role)
        )
    return AuthOut(
        user=UserOut.model_validate(user),
        workspace=WorkspaceOut.model_validate(workspace) if workspace else None,
        role=role,
        permissions=permissions,
        tokens=TokenOut(**tokens),
    )


@router.post("/register", response_model=AuthOut, status_code=201)
def register(payload: RegisterIn, request: Request, session: Session = Depends(get_session)):
    _login_limiter.check(f"register:{client_ip(request)}")
    user, workspace = auth_service.register(
        session,
        full_name=payload.full_name,
        password=payload.password,
        email=str(payload.email) if payload.email else None,
        phone=payload.phone,
        workspace_name=payload.workspace_name,
    )
    audit.record(
        session, workspace_id=workspace.id, user_id=user.id, action="create",
        entity_type="user", entity_id=user.id, ip=client_ip(request),
    )
    tokens = auth_service.login(session, user.email or user.phone, payload.password)[1]
    return _auth_payload(user, workspace, tokens, session)


@router.post("/login", response_model=AuthOut)
def login(payload: LoginIn, request: Request, session: Session = Depends(get_session)):
    _login_limiter.check(f"login:{client_ip(request)}")
    user, tokens = auth_service.login(session, payload.identifier, payload.password)
    memberships = workspaces.list_for_user(session, user.id)
    workspace = memberships[0][0] if memberships else None
    audit.record(
        session, workspace_id=workspace.id if workspace else None, user_id=user.id,
        action="login", entity_type="user", entity_id=user.id, ip=client_ip(request),
    )
    return _auth_payload(user, workspace, tokens, session)


@router.post("/telegram", response_model=AuthOut)
def telegram_login(payload: TelegramLoginIn, session: Session = Depends(get_session)):
    identity = verify_init_data(
        payload.init_data,
        settings.telegram_bot_token,
        settings.telegram_init_data_max_age_seconds,
    )
    user, tokens, workspace = auth_service.login_with_telegram(session, identity)
    return _auth_payload(user, workspace, tokens, session)


@router.get("/google/config")
def google_config() -> dict:
    """Public: tells the login page whether to show the Google button."""
    return {
        "enabled": bool(settings.google_client_id),
        "client_id": settings.google_client_id,
    }


@router.post("/google", response_model=AuthOut)
def google_login(
    payload: GoogleLoginIn,
    request: Request,
    session: Session = Depends(get_session),
):
    _login_limiter.check(f"google:{client_ip(request)}")
    identity = verify_credential(payload.credential, settings.google_client_id)
    user, tokens, workspace = auth_service.login_with_google(session, identity)
    audit.record(
        session,
        workspace_id=workspace.id if workspace else None,
        user_id=user.id,
        action="login",
        entity_type="user",
        entity_id=user.id,
        ip=client_ip(request),
    )
    return _auth_payload(user, workspace, tokens, session)


@router.post("/refresh", response_model=TokenOut)
def refresh(payload: RefreshIn, session: Session = Depends(get_session)):
    return TokenOut(**auth_service.refresh(session, payload.refresh_token))


@router.get("/me")
def me(
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
) -> dict:
    memberships = workspaces.list_for_user(session, user.id)
    return {
        "user": UserOut.model_validate(user),
        "memberships": [
            MembershipOut(
                workspace=WorkspaceOut.model_validate(ws),
                role=member.role,
                permissions=sorted(
                    p.value for p in workspaces.role_permissions(session, ws.id, member.role)
                ),
            )
            for ws, member in memberships
        ],
    }


@router.post("/logout")
def logout(user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    user.token_version += 1
    session.flush()
    return {"ok": True, "message": "تم تسجيل الخروج من كل الأجهزة"}
