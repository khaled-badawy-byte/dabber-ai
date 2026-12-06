"""Start, help, menu and navigation."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.bot.keyboards import main_menu
from app.core.config import settings
from app.services.context import Ctx

router = Router()

WELCOME = (
    "أهلًا بك في <b>دَبِّر</b> 👋\n"
    "مساعدك الذكي لإدارة تجارتك.\n"
    "ماذا تريد أن تفعل اليوم؟"
)


@router.message(Command("start"))
async def start(message: Message, ctx: Ctx | None = None) -> None:
    text = WELCOME
    if ctx is not None:
        text += f"\n\nالنشاط: <b>{ctx.workspace.name}</b> · {ctx.workspace.currency}"
    await message.answer(text, reply_markup=main_menu())


@router.message(Command("help"))
async def help_command(message: Message) -> None:
    await message.answer(
        "الأوامر المتاحة:\n"
        "/start — البداية\n"
        "/menu — القائمة الرئيسية\n"
        "/dashboard — ملخص اليوم\n"
        "/products — المخزون\n"
        "/sales — آخر المبيعات\n"
        "/expenses — المصروفات\n"
        "/reports — التقارير\n"
        "/settings — الإعدادات\n"
        "/cancel — إلغاء أي عملية\n\n"
        "وتقدر تكتب بالعامية مباشرة، مثل: «بعت 3 تيشيرتات بـ 250»."
    )


@router.message(Command("menu"))
async def menu_command(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(WELCOME, reply_markup=main_menu())


@router.message(Command("cancel"))
async def cancel_command(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("تم إلغاء العملية. رجعناك للقائمة.", reply_markup=main_menu())


@router.message(F.text.in_({"القائمة", "الغاء", "إلغاء"}))
async def text_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(WELCOME, reply_markup=main_menu())


@router.callback_query(F.data == "menu:home")
async def back_home(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text(WELCOME, reply_markup=main_menu())
    await callback.answer()


@router.message(Command("settings"))
async def settings_command(message: Message, ctx: Ctx) -> None:
    from app.services import subscriptions

    plan = subscriptions.current_plan(ctx.session, ctx.workspace_id)
    lines = [
        f"⚙️ <b>إعدادات {ctx.workspace.name}</b>",
        f"العملة: {ctx.workspace.currency} · المنطقة الزمنية: {ctx.workspace.timezone}",
        f"الخطة: {plan.name_ar}",
        f"دورك: {ctx.role}",
    ]
    if settings.telegram_webapp_url:
        lines.append(f"التطبيق: {settings.telegram_webapp_url}")
    else:
        lines.append("التطبيق المصغر غير مظبوط على السيرفر (TELEGRAM_WEBAPP_URL فاضي).")
    lines.append("الدفع الإلكتروني غير مفعّل — الترقية بيد الإدارة.")
    await message.answer("\n".join(lines), reply_markup=main_menu())
