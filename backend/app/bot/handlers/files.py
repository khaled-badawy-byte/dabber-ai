"""Voice notes, product photos and CSV/XLSX imports."""
from __future__ import annotations

import asyncio
import io

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from app.ai import agent
from app.ai import config as ai_config
from app.ai.vision import analyze_image, transcribe
from app.bot.keyboards import back_menu, main_menu
from app.core.errors import AIUnavailableError, AppError
from app.services import imports
from app.services.context import Ctx

router = Router()
MAX_FILE_BYTES = 10 * 1024 * 1024


async def _download(message: Message, file_id: str) -> bytes:
    buffer = io.BytesIO()
    await message.bot.download(file_id, destination=buffer)
    return buffer.getvalue()


@router.message(F.voice | F.audio)
async def voice(message: Message, ctx: Ctx) -> None:
    cfg = ai_config.load_config(ctx.session)
    if not cfg.enabled:
        await message.answer(
            "🎙️ الرسائل الصوتية محتاجة تفعيل الذكاء الاصطناعي عشان تتحول لنص. "
            "ممكن تكتب الطلب نصًا دلوقتي.",
            reply_markup=main_menu(),
        )
        return
    media = message.voice or message.audio
    await message.bot.send_chat_action(message.chat.id, "typing")
    audio = await _download(message, media.file_id)
    try:
        text = await asyncio.to_thread(
            transcribe, audio, media.mime_type or "audio/ogg", cfg
        )
    except AIUnavailableError as exc:
        await message.answer(f"⚠️ {exc.message}")
        return
    if not text:
        await message.answer("مقدرتش أفهم الصوت. جرّب تكتب الطلب.")
        return
    await message.answer(f"📝 سمعتك بتقول: «{text}»")
    result = await asyncio.to_thread(agent.run, ctx, message=text, channel="telegram")
    await message.answer(result["reply"], reply_markup=main_menu())
    pending = result.get("pending_action")
    if pending:
        await message.answer(
            "تحتاج تأكيدك قبل التنفيذ:",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                InlineKeyboardButton(text="✅ تأكيد", callback_data=f"ai:confirm:{pending['id']}"),
                InlineKeyboardButton(text="❌ إلغاء", callback_data=f"ai:cancel:{pending['id']}"),
            ]]),
        )


@router.message(F.photo)
async def photo(message: Message, ctx: Ctx) -> None:
    cfg = ai_config.load_config(ctx.session)
    if not cfg.enabled:
        await message.answer(
            "📷 تحليل الصور محتاج تفعيل الذكاء الاصطناعي. ممكن تكتب بيانات المنتج نصًا.",
            reply_markup=main_menu(),
        )
        return
    await message.bot.send_chat_action(message.chat.id, "typing")
    image = await _download(message, message.photo[-1].file_id)
    prompt = (
        "اقترح اسم تجاري قصير للمنتج في الصورة، وتصنيف واحد، ووصف في سطرين، "
        "وسعر بيع مقترح بالجنيه المصري مع تعليل مختصر. اكتب بالعربي."
    )
    try:
        answer = await asyncio.to_thread(analyze_image, image, "image/jpeg", prompt, cfg)
    except AIUnavailableError as exc:
        await message.answer(f"⚠️ {exc.message}")
        return
    await message.answer(f"🖼️ اقتراح للمنتج:\n\n{answer}\n\nراجع البيانات قبل الحفظ.", reply_markup=main_menu())


@router.message(F.document)
async def document(message: Message, ctx: Ctx, state: FSMContext) -> None:
    document = message.document
    name = (document.file_name or "").lower()
    if not name.endswith((".csv", ".xlsx", ".xlsm")):
        await message.answer("بستورد ملفات CSV أو XLSX بس.")
        return
    if document.file_size and document.file_size > MAX_FILE_BYTES:
        await message.answer("الملف أكبر من 10 ميجا.")
        return
    content = await _download(message, document.file_id)
    kind = "customers" if "customer" in name or "عميل" in name else "products"
    try:
        job = imports.preview(
            ctx.session, ctx.workspace_id, user_id=ctx.user_id, kind=kind,
            filename=document.file_name or "upload.csv", content=content,
        )
    except AppError as exc:
        await message.answer(f"⚠️ {exc.message}")
        return
    lines = [
        f"📄 معاينة الملف ({kind})",
        f"صفوف صالحة: {job.rows_ok} · صفوف فيها مشاكل: {job.rows_failed}",
    ]
    for row in job.preview[:5]:
        lines.append(f"• {row.get('name')} — {row.get('sale_price', '')}")
    if job.errors:
        lines.append("أول مشكلة: " + job.errors[0])
    await state.clear()
    await message.answer(
        "\n".join(lines),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="✅ استورد", callback_data=f"import:confirm:{job.id}"),
            InlineKeyboardButton(text="❌ إلغاء", callback_data="menu:home"),
        ]]),
    )


@router.callback_query(F.data.startswith("import:confirm:"))
async def confirm_import(callback: CallbackQuery, ctx: Ctx) -> None:
    job_id = callback.data.split(":", 2)[2]
    job = imports.confirm(ctx.session, ctx.workspace_id, job_id, user_id=ctx.user_id)
    await callback.message.edit_text(
        f"✅ تم الاستيراد: {job.rows_ok} صف، وفشل {job.rows_failed}.",
        reply_markup=back_menu(),
    )
    await callback.answer("تم")
