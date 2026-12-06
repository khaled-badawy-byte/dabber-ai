"""Inline and reply keyboards (Arabic, RTL-friendly ordering)."""
from __future__ import annotations

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    WebAppInfo,
)

from app.core.config import settings

MENU_BUTTONS = [
    ("📊 لوحة التحكم", "menu:dashboard"),
    ("📦 المخزون", "menu:inventory"),
    ("🧾 تسجيل بيع", "menu:sale"),
    ("💸 المصروفات", "menu:expenses"),
    ("👥 العملاء", "menu:customers"),
    ("🚚 الطلبات", "menu:orders"),
    ("📈 التقارير", "menu:reports"),
    ("🤖 مساعد AI", "menu:ai"),
    ("⚙️ الإعدادات", "menu:settings"),
]


def main_menu() -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for index in range(0, len(MENU_BUTTONS), 2):
        row = [
            InlineKeyboardButton(text=label, callback_data=data)
            for label, data in MENU_BUTTONS[index:index + 2]
        ]
        rows.append(row)
    if settings.telegram_webapp_url:
        rows.append([InlineKeyboardButton(text="📱 افتح التطبيق", web_app=WebAppInfo(url=settings.telegram_webapp_url))])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def back_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="⬅️ القائمة", callback_data="menu:home")]]
    )


def products_picker(products, action: str) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(
            text=f"{p.name} — متاح {p.quantity}",
            callback_data=f"{action}:{p.id}",
        )]
        for p in products
    ]
    rows.append([InlineKeyboardButton(text="⬅️ القائمة", callback_data="menu:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def confirm_cancel(confirm_data: str, cancel_data: str = "menu:home") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ تأكيد", callback_data=confirm_data),
        InlineKeyboardButton(text="❌ إلغاء", callback_data=cancel_data),
    ]])


def categories_picker(categories) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=c.name, callback_data=f"expcat:{c.id}")]
        for c in categories[:8]
    ]
    rows.append([InlineKeyboardButton(text="بدون تصنيف", callback_data="expcat:none")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def reply_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="القائمة"), KeyboardButton(text="إلغاء")],
        ],
        resize_keyboard=True,
    )
