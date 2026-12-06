"""Password hashing and JWT issue/verify."""
from __future__ import annotations

from datetime import timedelta
from typing import Any, Literal

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import settings
from app.core.errors import AuthError
from app.core.utils import utcnow

_hasher = PasswordHasher()

TokenType = Literal["access", "refresh"]
AUD_APP = "dabber-app"
AUD_ADMIN = "dabber-admin"


def hash_password(password: str) -> str:
    if len(password) < 8:
        raise AuthError("كلمة السر لازم تكون 8 حروف أو أكثر")
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    if not password_hash:
        return False
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def _encode(sub: str, typ: TokenType, audience: str, expires: timedelta, **claims: Any) -> str:
    now = utcnow()
    payload = {
        "sub": sub,
        "typ": typ,
        "aud": audience,
        "iat": int(now.timestamp()),
        "exp": int((now + expires).timestamp()),
        **claims,
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def create_access_token(user_id: str, *, token_version: int = 0, audience: str = AUD_APP) -> str:
    return _encode(
        user_id, "access", audience, timedelta(minutes=settings.access_token_minutes),
        ver=token_version,
    )


def create_refresh_token(user_id: str, *, token_version: int = 0, audience: str = AUD_APP) -> str:
    return _encode(
        user_id, "refresh", audience, timedelta(days=settings.refresh_token_days),
        ver=token_version,
    )


def decode_token(token: str, *, expected_type: TokenType, audience: str = AUD_APP) -> dict:
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.jwt_algorithm],
            audience=audience,
        )
    except jwt.ExpiredSignatureError as exc:
        raise AuthError("انتهت صلاحية الجلسة، سجّل دخول تاني") from exc
    except jwt.InvalidTokenError as exc:
        raise AuthError("جلسة غير صالحة") from exc
    if payload.get("typ") != expected_type:
        raise AuthError("نوع الجلسة غير صحيح")
    return payload
