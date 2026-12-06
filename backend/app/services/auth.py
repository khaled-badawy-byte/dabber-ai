"""Registration, login, Telegram login and token refresh."""
from __future__ import annotations

import re

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AuthError, ConflictError, ValidationError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.core.google_auth import GoogleIdentity
from app.core.telegram_auth import TelegramIdentity
from app.core.utils import utcnow
from app.models.user import User, Workspace
from app.services import workspaces

PHONE_RE = re.compile(r"^\+?\d{8,15}$")


def normalize_phone(raw: str) -> str:
    digits = re.sub(r"[^\d+]", "", raw or "")
    if digits.startswith("00"):
        digits = "+" + digits[2:]
    if not digits.startswith("+"):
        if digits.startswith("0") and len(digits) == 11:  # Egyptian local format
            digits = "+20" + digits[1:]
        else:
            digits = "+" + digits
    if not PHONE_RE.match(digits):
        raise ValidationError("رقم الموبايل غير صالح")
    return digits


def _tokens(user: User) -> dict:
    return {
        "access_token": create_access_token(user.id, token_version=user.token_version),
        "refresh_token": create_refresh_token(user.id, token_version=user.token_version),
        "token_type": "bearer",
        "expires_in": settings.access_token_minutes * 60,
    }


def find_user(session: Session, identifier: str) -> User | None:
    ident = (identifier or "").strip()
    if not ident:
        return None
    stmt = select(User).where(User.email == ident.lower())
    cleaned = re.sub(r"[^\d+]", "", ident)
    if PHONE_RE.match(cleaned):
        try:
            stmt = select(User).where(
                or_(User.phone == normalize_phone(ident), User.email == ident.lower())
            )
        except ValidationError:
            pass
    return session.execute(stmt).scalar_one_or_none()


def register(
    session: Session,
    *,
    full_name: str,
    password: str,
    email: str | None = None,
    phone: str | None = None,
    workspace_name: str | None = None,
    telegram_id: int | None = None,
) -> tuple[User, Workspace]:
    if not email and not phone:
        raise ValidationError("لازم إيميل أو رقم موبايل")
    phone = normalize_phone(phone) if phone else None
    email = email.strip().lower() if email else None

    if email and session.execute(select(User).where(User.email == email)).scalar_one_or_none():
        raise ConflictError("الإيميل ده مسجل بالفعل")
    if phone and session.execute(select(User).where(User.phone == phone)).scalar_one_or_none():
        raise ConflictError("رقم الموبايل ده مسجل بالفعل")
    if telegram_id and session.execute(
        select(User).where(User.telegram_id == telegram_id)
    ).scalar_one_or_none():
        raise ConflictError("حساب تليجرام ده مربوط بمستخدم تاني")

    user = User(
        full_name=(full_name or "").strip() or "مستخدم دَبِّر",
        email=email,
        phone=phone,
        password_hash=hash_password(password) if password else None,
        telegram_id=telegram_id,
        last_login_at=utcnow(),
    )
    session.add(user)
    session.flush()

    workspace = workspaces.create_workspace(
        session,
        owner=user,
        name=workspace_name or f"نشاط {user.full_name}".strip(),
    )
    return user, workspace


def login(session: Session, identifier: str, password: str) -> tuple[User, dict]:
    user = find_user(session, identifier)
    if user is None or not verify_password(password, user.password_hash):
        raise AuthError("بيانات الدخول غير صحيحة")
    if not user.is_active:
        raise AuthError("الحساب موقوف. كلم الدعم")
    user.last_login_at = utcnow()
    session.flush()
    return user, _tokens(user)


def login_with_telegram(session: Session, identity: TelegramIdentity) -> tuple[User, dict, Workspace]:
    user = session.execute(
        select(User).where(User.telegram_id == identity.telegram_id)
    ).scalar_one_or_none()

    if user is None:
        user = User(
            telegram_id=identity.telegram_id,
            username=identity.username,
            full_name=" ".join(
                part for part in [identity.first_name, identity.last_name] if part
            ) or (identity.username or "مستخدم دَبِّر"),
            language=identity.language_code or "ar",
            last_login_at=utcnow(),
        )
        session.add(user)
        session.flush()
    if not user.is_active:
        raise AuthError("الحساب موقوف. كلم الدعم")
    user.last_login_at = utcnow()
    user.username = identity.username or user.username
    session.flush()

    owned = workspaces.list_for_user(session, user.id)
    if not owned:
        workspace = workspaces.create_workspace(
            session, owner=user, name=f"نشاط {user.full_name}".strip()
        )
    else:
        workspace = owned[0][0]
    return user, _tokens(user), workspace


def login_with_google(
    session: Session, identity: GoogleIdentity
) -> tuple[User, dict, Workspace]:
    """Sign in with a verified Google identity, creating the account on first use."""
    user = session.execute(
        select(User).where(User.email == identity.email)
    ).scalar_one_or_none()

    if user is None:
        full_name = (identity.name or "").strip() or "مستخدم دَبِّر"
        user, workspace = register(
            session,
            full_name=full_name,
            password="",  # Google accounts sign in with Google, never with a password
            email=identity.email,
            workspace_name=f"نشاط {full_name}".strip(),
        )
        return user, _tokens(user), workspace

    if not user.is_active:
        raise AuthError("الحساب موقوف. كلم الدعم")
    user.last_login_at = utcnow()
    session.flush()

    owned = workspaces.list_for_user(session, user.id)
    if owned:
        workspace = owned[0][0]
    else:
        workspace = workspaces.create_workspace(
            session, owner=user, name=f"نشاط {user.full_name}".strip()
        )
    return user, _tokens(user), workspace


def refresh(session: Session, refresh_token: str) -> dict:
    payload = decode_token(refresh_token, expected_type="refresh")
    user = session.get(User, payload.get("sub"))
    if user is None or not user.is_active:
        raise AuthError("الحساب غير متاح")
    if int(payload.get("ver", 0)) != user.token_version:
        raise AuthError("الجلسة اتلغت، سجّل دخول تاني")
    return _tokens(user)


def user_from_access_token(session: Session, token: str) -> User:
    payload = decode_token(token, expected_type="access")
    user = session.get(User, payload.get("sub"))
    if user is None or not user.is_active:
        raise AuthError("الحساب غير متاح")
    if int(payload.get("ver", 0)) != user.token_version:
        raise AuthError("الجلسة اتلغت، سجّل دخول تاني")
    return user


def bootstrap_admin(session: Session) -> User | None:
    """Create the platform admin from env on first startup (no hard-coded secrets)."""
    if not settings.admin_password:
        return None
    existing = session.execute(
        select(User).where(User.email == settings.admin_email.lower())
    ).scalar_one_or_none()
    if existing:
        if not existing.is_platform_admin:
            existing.is_platform_admin = True
            session.flush()
        return existing
    admin = User(
        email=settings.admin_email.lower(),
        full_name="مدير المنصة",
        password_hash=hash_password(settings.admin_password),
        is_platform_admin=True,
        telegram_id=settings.admin_telegram_id,
    )
    session.add(admin)
    session.flush()
    return admin
