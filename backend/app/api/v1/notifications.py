"""In-app notifications and per-user preferences."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_ctx, require
from app.core.permissions import Permission
from app.models.enums import NotificationType
from app.schemas.platform import NotificationOut, NotificationPreferencesIn
from app.services import notifications
from app.services.context import Ctx

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
def list_notifications(
    unread_only: bool = False,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: Ctx = Depends(get_ctx),
) -> dict:
    items = notifications.list_for(
        ctx.session, ctx.workspace_id, user_id=ctx.user_id,
        unread_only=unread_only, limit=limit, offset=offset,
    )
    return {
        "items": [NotificationOut.model_validate(n) for n in items],
        "unread": notifications.unread_count(ctx.session, ctx.workspace_id, ctx.user_id),
    }


@router.post("/{notification_id}/read", response_model=NotificationOut)
def mark_read(notification_id: str, ctx: Ctx = Depends(get_ctx)):
    return NotificationOut.model_validate(
        notifications.mark_read(ctx.session, ctx.workspace_id, notification_id)
    )


@router.post("/read-all")
def mark_all(ctx: Ctx = Depends(get_ctx)) -> dict:
    count = notifications.mark_all_read(ctx.session, ctx.workspace_id, ctx.user_id)
    return {"ok": True, "updated": count}


@router.get("/preferences")
def get_preferences(ctx: Ctx = Depends(get_ctx)) -> dict:
    return {
        "disabled_types": notifications.get_preferences(ctx.session, ctx.workspace_id, ctx.user_id),
        "types": [
            {"code": t.value, "label": notifications.NOTIFICATION_LABELS[t]}
            for t in NotificationType
        ],
    }


@router.put("/preferences")
def set_preferences(payload: NotificationPreferencesIn, ctx: Ctx = Depends(get_ctx)) -> dict:
    return {
        "disabled_types": notifications.set_preferences(
            ctx.session, ctx.workspace_id, ctx.user_id, payload.disabled_types
        )
    }
