"""Verification of Google Identity Services ID tokens.

The "Continue with Google" button hands the page a signed JWT. Nothing from it is
trusted until the signature, audience, issuer and expiry all check out. Only the
public client id is needed, so no client secret is stored anywhere.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import jwt
from jwt import PyJWKClient

from app.core.errors import AuthError

GOOGLE_CERTS_URL = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = ("accounts.google.com", "https://accounts.google.com")


@dataclass(frozen=True)
class GoogleIdentity:
    subject: str
    email: str
    name: str | None
    picture: str | None


@lru_cache(maxsize=1)
def _jwks() -> PyJWKClient:
    return PyJWKClient(GOOGLE_CERTS_URL)


def verify_credential(credential: str, client_id: str | None) -> GoogleIdentity:
    if not client_id:
        raise AuthError("الدخول بجوجل مش متفعّل على السيرفر")
    token = (credential or "").strip()
    if not token:
        raise AuthError("توكن جوجل غير صالح")
    try:
        key = _jwks().get_signing_key_from_jwt(token).key
        claims = jwt.decode(
            token,
            key,
            algorithms=["RS256"],
            audience=client_id,
            issuer=list(GOOGLE_ISSUERS),
            options={"require": ["exp", "iat", "aud", "iss", "sub"]},
            leeway=60,
        )
    except Exception as exc:  # noqa: BLE001 - any failure means "do not trust it"
        raise AuthError("توكن جوجل غير صالح") from exc

    email = (claims.get("email") or "").strip().lower()
    verified = claims.get("email_verified")
    if isinstance(verified, str):
        verified = verified.lower() == "true"
    if not email or not verified:
        raise AuthError("إيميل جوجل ده مش متأكد عليه")
    return GoogleIdentity(
        subject=str(claims["sub"]),
        email=email,
        name=claims.get("name"),
        picture=claims.get("picture"),
    )
