"""Per-update DB session and user/workspace resolution."""
from __future__ import annotations

import logging
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from app.core.errors import AppError
from app.database.session import session_scope
from app.models.user import User
from app.services import auth as auth_service
from app.services import workspaces
from app.services.context import Ctx

log = logging.getLogger("dabber.bot")


class ContextMiddleware(BaseMiddleware):
    """Opens one transaction per update and builds the tenant context."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        with session_scope() as session:
            data["session"] = session
            telegram_user = data.get("event_from_user")
            if telegram_user is not None:
                user = session.query(User).filter(User.telegram_id == telegram_user.id).one_or_none()
                if user is None:
                    # The bot never trusts a bare Telegram id: it creates a real
                    # user + workspace the first time, then always reads them back.
                    user, _ = auth_service.register(
                        session,
                        full_name=telegram_user.full_name or "مستخدم دَبِّر",
                        password=None,
                        telegram_id=telegram_user.id,
                        workspace_name=f"نشاط {telegram_user.full_name or 'جديد'}",
                    )
                memberships = workspaces.list_for_user(session, user.id)
                if memberships:
                    workspace, member = memberships[0]
                    permissions = workspaces.role_permissions(session, workspace.id, member.role)
                    data["ctx"] = Ctx(
                        session=session, user=user, workspace=workspace,
                        member=member, permissions=permissions,
                    )
                    data["user"] = user
                else:
                    data["user"] = user
            try:
                return await handler(event, data)
            except AppError as exc:
                target = event if isinstance(event, (Message, CallbackQuery)) else None
                if isinstance(target, CallbackQuery):
                    await target.answer(exc.message, show_alert=True)
                elif isinstance(target, Message):
                    await target.answer(f"⚠️ {exc.message}")
                return None
