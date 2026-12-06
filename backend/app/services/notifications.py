"""Notification engine: create, dedupe, list, preferences."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.core.utils import utcnow
from app.models.enums import NotificationType
from app.models.system import Notification, NotificationPreference

NOTIFICATION_LABELS = {
    NotificationType.LOW_STOCK: "مخزون منخفض",
    NotificationType.OUT_OF_STOCK: "منتج نافد",
    NotificationType.NEW_ORDER: "طلب جديد",
    NotificationType.ORDER_DELAYED: "طلب متأخر",
    NotificationType.SALE: "عملية بيع",
    NotificationType.CUSTOMER_FOLLOWUP: "متابعة عميل",
    NotificationType.PERIODIC_REPORT: "تقرير دوري",
    NotificationType.SUBSCRIPTION_EXPIRING: "اشتراك قرب ينتهي",
}


def _preferences(session: Session, workspace_id: str, user_id: str | None) -> list[str]:
    if not user_id:
        return []
    row = session.execute(
        select(NotificationPreference).where(
            NotificationPreference.workspace_id == workspace_id,
            NotificationPreference.user_id == user_id,
        )
    ).scalar_one_or_none()
    return list(row.disabled_types or []) if row else []


def create(
    session: Session,
    *,
    workspace_id: str,
    type: str,
    title: str,
    body: str = "",
    data: dict | None = None,
    user_id: str | None = None,
    dedupe_hours: int = 24,
) -> Notification | None:
    """Creates a notification unless the same one already fired recently."""
    if type in _preferences(session, workspace_id, user_id):
        return None
    data = data or {}
    recent_cut = utcnow() - timedelta(hours=dedupe_hours)
    stmt = select(Notification).where(
        Notification.workspace_id == workspace_id,
        Notification.type == type,
        Notification.created_at >= recent_cut,
    )
    if data.get("reference_id"):
        stmt = stmt.where(Notification.data["reference_id"].as_string() == str(data["reference_id"]))
    if session.execute(stmt.limit(1)).scalar_one_or_none() is not None:
        return None

    note = Notification(
        workspace_id=workspace_id,
        user_id=user_id,
        type=type,
        title=title,
        body=body,
        data=data,
    )
    session.add(note)
    session.flush()
    return note


def list_for(
    session: Session, workspace_id: str, *, user_id: str | None = None,
    unread_only: bool = False, limit: int = 50, offset: int = 0,
) -> list[Notification]:
    stmt = select(Notification).where(Notification.workspace_id == workspace_id)
    if user_id:
        stmt = stmt.where((Notification.user_id == user_id) | (Notification.user_id.is_(None)))
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    stmt = stmt.order_by(Notification.created_at.desc()).limit(limit).offset(offset)
    return list(session.execute(stmt).scalars().all())


def unread_count(session: Session, workspace_id: str, user_id: str | None = None) -> int:
    stmt = select(func.count()).select_from(Notification).where(
        Notification.workspace_id == workspace_id, Notification.is_read.is_(False)
    )
    if user_id:
        stmt = stmt.where((Notification.user_id == user_id) | (Notification.user_id.is_(None)))
    return int(session.execute(stmt).scalar_one())


def mark_read(session: Session, workspace_id: str, notification_id: str) -> Notification:
    note = session.execute(
        select(Notification).where(
            Notification.workspace_id == workspace_id, Notification.id == notification_id
        )
    ).scalar_one_or_none()
    if note is None:
        raise NotFoundError("الإشعار غير موجود")
    note.is_read = True
    session.flush()
    return note


def mark_all_read(session: Session, workspace_id: str, user_id: str | None = None) -> int:
    notes = list_for(session, workspace_id, user_id=user_id, unread_only=True, limit=500)
    for note in notes:
        note.is_read = True
    session.flush()
    return len(notes)


def get_preferences(session: Session, workspace_id: str, user_id: str) -> list[str]:
    return _preferences(session, workspace_id, user_id)


def set_preferences(session: Session, workspace_id: str, user_id: str, disabled: list[str]) -> list[str]:
    row = session.execute(
        select(NotificationPreference).where(
            NotificationPreference.workspace_id == workspace_id,
            NotificationPreference.user_id == user_id,
        )
    ).scalar_one_or_none()
    if row is None:
        row = NotificationPreference(workspace_id=workspace_id, user_id=user_id, disabled_types=[])
        session.add(row)
        session.flush()
    valid = {t.value for t in NotificationType}
    row.disabled_types = sorted({t for t in disabled if t in valid})
    session.flush()
    return row.disabled_types
