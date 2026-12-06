"""Free-text messages go to the AI agent (or a clear 'AI is off' answer)."""
from __future__ import annotations

import asyncio

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from app.ai import agent
from app.ai import config as ai_config
from app.bot.keyboards import back_menu, main_menu
from app.core.errors import AIUnavailableError
from app.services.context import Ctx

router = Router()
AI_OFF = (
    "🤖 ميزات الذكاء الاصطناعي غير مفعّلة على السيرفر حاليًا.\n"
    "كل الأنظمة التانية شغالة: المخزون، المبيعات، المصروفات، العملاء، الطلبات والتقارير.\n"
    "لو محتاج تفعّلها، ضيف مفتاح المزود من إعدادات الإدارة."
)


@router.callback_query(F.data == "menu:ai")
async def ai_menu(callback: CallbackQuery, ctx: Ctx) -> None:
    cfg = ai_config.load_config(ctx.session)
    if not cfg.enabled:
        await callback.message.edit_text(AI_OFF, reply_markup=back_menu())
    else:
        await callback.message.edit_text(
            "🤖 اكتب طلبك بالعامية، مثال:\n"
            "• بعت 3 تيشيرتات بـ 250\n"
            "• إيه أكتر منتج بيحقق ربح؟\n"
            "• مصاريف الشهر كام؟",
            reply_markup=back_menu(),
        )
    await callback.answer()


@router.message(F.text & ~F.text.startswith("/"))
async def free_text(message: Message, state: FSMContext, ctx: Ctx) -> None:
    if await state.get_state() is not None:
        return  # a guided flow is running
    cfg = ai_config.load_config(ctx.session)
    if not cfg.enabled:
        await message.answer(AI_OFF, reply_markup=main_menu())
        return
    await message.bot.send_chat_action(message.chat.id, "typing")
    try:
        result = await asyncio.to_thread(agent.run, ctx, message=message.text, channel="telegram")
    except AIUnavailableError as exc:
        await message.answer(f"⚠️ {exc.message}", reply_markup=main_menu())
        return
    await message.answer(result["reply"], reply_markup=main_menu())
    pending = result.get("pending_action")
    if pending:
        keyboard = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="✅ تأكيد", callback_data=f"ai:confirm:{pending['id']}"),
            InlineKeyboardButton(text="❌ إلغاء", callback_data=f"ai:cancel:{pending['id']}"),
        ]])
        await message.answer("تحتاج تأكيدك قبل التنفيذ:", reply_markup=keyboard)


@router.callback_query(F.data.startswith("ai:confirm:"))
async def confirm_action(callback: CallbackQuery, ctx: Ctx) -> None:
    action_id = callback.data.split(":", 2)[2]
    try:
        result = await asyncio.to_thread(agent.confirm, ctx, action_id)
    except AIUnavailableError as exc:
        await callback.answer(exc.message, show_alert=True)
        return
    await callback.message.edit_text(f"✅ {result['reply']}", reply_markup=back_menu())
    await callback.answer("تم التنفيذ")


@router.callback_query(F.data.startswith("ai:cancel:"))
async def cancel_action(callback: CallbackQuery, ctx: Ctx) -> None:
    action_id = callback.data.split(":", 2)[2]
    agent.cancel(ctx, action_id)
    await callback.message.edit_text("تم الإلغاء، مفيش حاجة اتسجلت.", reply_markup=back_menu())
    await callback.answer()
