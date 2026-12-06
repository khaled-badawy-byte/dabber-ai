"""AI configuration: environment defaults, optional encrypted DB override."""
from __future__ import annotations

import base64
import hashlib
from dataclasses import dataclass

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.subscription import PlatformSetting

AI_SETTING_KEY = "ai_config"


def _fernet() -> Fernet:
    digest = hashlib.sha256(settings.secret_key.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt_secret(value: str) -> str | None:
    try:
        return _fernet().decrypt(value.encode()).decode()
    except (InvalidToken, ValueError):
        return None


@dataclass
class AIConfig:
    provider: str
    base_url: str | None
    api_key: str | None
    model: str | None
    timeout: float
    max_tokens: int
    temperature: float | None

    @property
    def enabled(self) -> bool:
        return self.provider != "none" and bool(self.api_key) and bool(self.model)


def load_config(session: Session | None = None) -> AIConfig:
    provider = settings.ai_provider
    base_url = settings.ai_api_base_url
    api_key = settings.ai_api_key
    model = settings.ai_model
    temperature = settings.ai_temperature
    max_tokens = settings.ai_max_tokens
    timeout = settings.ai_timeout_seconds

    if session is not None:
        row = session.execute(
            select(PlatformSetting).where(PlatformSetting.key == AI_SETTING_KEY)
        ).scalar_one_or_none()
        if row and row.value:
            value = row.value
            provider = value.get("provider", provider)
            base_url = value.get("base_url", base_url)
            model = value.get("model", model)
            temperature = value.get("temperature", temperature)
            max_tokens = value.get("max_tokens", max_tokens)
            if value.get("api_key_encrypted"):
                decrypted = decrypt_secret(value["api_key_encrypted"])
                if decrypted:
                    api_key = decrypted
    return AIConfig(
        provider=provider or "none",
        base_url=base_url,
        api_key=api_key,
        model=model,
        timeout=float(timeout),
        max_tokens=int(max_tokens),
        temperature=temperature,
    )


def save_config(
    session: Session,
    *,
    provider: str,
    base_url: str | None,
    model: str | None,
    api_key: str | None,
    temperature: float | None,
    max_tokens: int,
) -> PlatformSetting:
    row = session.execute(
        select(PlatformSetting).where(PlatformSetting.key == AI_SETTING_KEY)
    ).scalar_one_or_none()
    value = {
        "provider": provider,
        "base_url": base_url,
        "model": model,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if api_key:
        value["api_key_encrypted"] = encrypt_secret(api_key)
    elif row and (row.value or {}).get("api_key_encrypted"):
        value["api_key_encrypted"] = row.value["api_key_encrypted"]
    if row is None:
        row = PlatformSetting(key=AI_SETTING_KEY, value=value)
        session.add(row)
    else:
        row.value = value
    session.flush()
    return row


def masked_config(session: Session) -> dict:
    cfg = load_config(session)
    return {
        "provider": cfg.provider,
        "base_url": cfg.base_url,
        "model": cfg.model,
        "temperature": cfg.temperature,
        "max_tokens": cfg.max_tokens,
        "enabled": cfg.enabled,
        "api_key_set": bool(cfg.api_key),
    }
