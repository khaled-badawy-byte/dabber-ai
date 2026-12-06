"""Telegram bot entrypoint: python -m app.bot.main"""
from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from app.bot.handlers import ai as ai_handlers
from app.bot.handlers import common, files, flows, menu
from app.bot.middlewares import ContextMiddleware
from app.bot.notifier import push_loop
from app.core.config import settings
from app.core.logging import setup_logging
from app.database.session import session_scope
from app.services import auth as auth_service
from app.services import subscriptions

log = logging.getLogger("dabber.bot")


def build_dispatcher() -> Dispatcher:
    dispatcher = Dispatcher(storage=MemoryStorage())
    middleware = ContextMiddleware()
    dispatcher.message.middleware(middleware)
    dispatcher.callback_query.middleware(middleware)

    # Order matters: guided flows first, then menu commands, then free text -> AI.
    dispatcher.include_router(common.router)
    dispatcher.include_router(menu.router)
    dispatcher.include_router(flows.router)
    dispatcher.include_router(files.router)
    dispatcher.include_router(ai_handlers.router)
    return dispatcher


async def main() -> None:
    setup_logging(settings.log_level)
    if not settings.telegram_bot_token:
        raise SystemExit(
            "TELEGRAM_BOT_TOKEN مش موجود. اعمل بوت من BotFather وحط التوكن في .env"
        )
    with session_scope() as session:
        subscriptions.seed_plans(session)
        auth_service.bootstrap_admin(session)

    bot = Bot(
        token=settings.telegram_bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dispatcher = build_dispatcher()
    notifier = asyncio.create_task(push_loop(bot))
    log.info("bot polling started")
    try:
        await dispatcher.start_polling(bot, allowed_updates=dispatcher.resolve_used_update_types())
    finally:
        notifier.cancel()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
