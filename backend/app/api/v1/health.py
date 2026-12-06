"""Health and capability probe."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.ai import config as ai_config
from app.api.deps import get_session
from app.core.config import settings

router = APIRouter(tags=["health"])


@router.get("/health")
def health(session: Session = Depends(get_session)) -> dict:
    db_ok = True
    db_error = None
    try:
        session.execute(text("SELECT 1"))
    except Exception as exc:  # pragma: no cover
        db_ok = False
        db_error = str(exc)
    cfg = ai_config.load_config(session)
    return {
        "status": "ok" if db_ok else "degraded",
        "database": {"ok": db_ok, "error": db_error},
        "ai": {"enabled": cfg.enabled, "provider": cfg.provider},
        "telegram": {"configured": bool(settings.telegram_bot_token)},
        "google": {"enabled": bool(settings.google_client_id)},
        "payments": {"online_enabled": False, "mode": "manual_admin_activation"},
        "env": settings.env,
    }
