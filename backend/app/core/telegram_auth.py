"""Server-side verification of Telegram WebApp initData (official algorithm).

https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app
The user id is only trusted after the HMAC check passes, and stale payloads are
rejected by the auth_date window.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from urllib.parse import parse_qsl

from app.core.errors import AuthError


@dataclass(frozen=True)
class TelegramIdentity:
    telegram_id: int
    username: str | None
    first_name: str | None
    last_name: str | None
    language_code: str | None
    auth_date: int


def _secret_key(bot_token: str) -> bytes:
    return hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()


def compute_hash(data_check_string: str, bot_token: str) -> str:
    return hmac.new(
        _secret_key(bot_token), data_check_string.encode(), hashlib.sha256
    ).hexdigest()


def verify_init_data(
    init_data: str,
    bot_token: str | None,
    max_age_seconds: int = 3600,
    *,
    now: int | None = None,
) -> TelegramIdentity:
    if not bot_token:
        raise AuthError("البوت مش مظبوط على السيرفر (TELEGRAM_BOT_TOKEN ناقص)")
    if not init_data or "hash=" not in init_data:
        raise AuthError("بيانات تليجرام ناقصة")

    pairs = parse_qsl(init_data, keep_blank_values=True, strict_parsing=False)
    received_hash = dict(pairs).get("hash", "")
    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(pairs) if k != "hash")
    expected = compute_hash(data_check_string, bot_token)
    if not hmac.compare_digest(expected, received_hash):
        raise AuthError("بيانات تليجرام غير صالحة (توقيع غلط)")

    fields = dict(pairs)
    try:
        auth_date = int(fields.get("auth_date", "0"))
    except ValueError as exc:
        raise AuthError("auth_date غير صالح") from exc

    current = int(now if now is not None else time.time())
    if auth_date <= 0 or current - auth_date > max_age_seconds:
        raise AuthError("الجلسة قديمة، اقفل التطبيق وافتحه تاني")
    if auth_date - current > 60:
        raise AuthError("auth_date في المستقبل، بيانات غير مقبولة")

    raw_user = fields.get("user")
    if not raw_user:
        raise AuthError("بيانات المستخدم غير موجودة")
    try:
        user = json.loads(raw_user)
    except json.JSONDecodeError as exc:
        raise AuthError("بيانات المستخدم غير صالحة") from exc
    if "id" not in user:
        raise AuthError("بيانات المستخدم غير مكتملة")

    return TelegramIdentity(
        telegram_id=int(user["id"]),
        username=user.get("username"),
        first_name=user.get("first_name"),
        last_name=user.get("last_name"),
        language_code=user.get("language_code"),
        auth_date=auth_date,
    )


def build_init_data(bot_token: str, user: dict, auth_date: int | None = None, extra: dict | None = None) -> str:
    """Test/dev helper that produces a correctly signed initData string."""
    fields = {
        "auth_date": str(auth_date if auth_date is not None else int(time.time())),
        "query_id": "AAHdF6IQAAAAAN0XohDhrOrc",
        "user": json.dumps(user, separators=(",", ":"), ensure_ascii=False),
        **(extra or {}),
    }
    dcs = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    fields["hash"] = compute_hash(dcs, bot_token)
    return "&".join(f"{k}={v}" for k, v in fields.items())
