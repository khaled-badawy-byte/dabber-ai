"""Pushes new in-app notifications to the workspace owner's Telegram chat."""
from __future__ import annotations

import asyncio
import logging

from sqlalchemy import select

from app.core.utils import utcnow
from app.database.session import session_scope
from app.models.system import Notification
from app.models.user import User, Workspace, WorkspaceMember

log = logging.getLogger("dabber.bot.notifier")


def collect_pending(limit: int = 20) -> list[tuple[int, str]]:
    """Returns (telegram_id, message text) for notifications not yet pushed."""
    out: list[tuple[int, str]] = []
    with session_scope() as session:
        rows = session.execute(
            select(Notification).where(Notification.sent_to_bot_at.is_(None))
            .order_by(Notification.created_at).limit(limit)
        ).scalars().all()
        for note in rows:
            owner = session.execute(
                select(User).join(WorkspaceMember, WorkspaceMember.user_id == User.id)
                .join(Workspace, Workspace.id == WorkspaceMember.workspace_id)
                .where(Workspace.id == note.workspace_id,
                       WorkspaceMember.role == "owner",
                       User.telegram_id.is_not(None))
            ).scalars().first()
            if owner is not None:
                out.append((owner.telegram_id, f"🔔 {note.title}\n{note.body}"))
            note.sent_to_bot_at = utcnow()
    return out


async def push_loop(bot, interval_seconds: int = 60) -> None:
    while True:
        try:
            pending = await asyncio.to_thread(collect_pending)
            for telegram_id, text in pending:
                try:
                    await bot.send_message(telegram_id, text)
                except Exception as exc:  # user blocked the bot, etc.
                    log.warning("notification push failed for %s: %s", telegram_id, exc)
        except Exception:
            log.exception("notification loop error")
        await asyncio.sleep(interval_seconds)
