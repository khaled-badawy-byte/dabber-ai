"""Menu screens: dashboard, inventory, customers, orders, reports."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery

from app.bot.keyboards import back_menu, products_picker
from app.models.enums import ORDER_STATUS_AR, OrderStatus
from app.services import crm, inventory, orders, reports
from app.services.context import Ctx

router = Router()


@router.callback_query(F.data == "menu:dashboard")
async def dashboard(callback: CallbackQuery, ctx: Ctx) -> None:
    data = reports.dashboard(ctx.session, ctx.workspace_id)
    text = (
        f"📊 <b>{ctx.workspace.name}</b>\n\n"
        f"مبيعات اليوم: {data['today']['sales_total']} {ctx.workspace.currency} "
        f"({data['today']['sales_count']} عملية)\n"
        f"إيراد الشهر: {data['period']['net_revenue']}\n"
        f"صافي ربح الشهر: {data['period']['net_profit']}\n"
        f"مصروفات الشهر: {data['period']['expenses']}\n"
        f"طلبات مفتوحة: {data['orders_open']}\n"
        f"منتجات: {data['products_count']} · نواقص: {data['low_stock_count']}"
    )
    await callback.message.edit_text(text, reply_markup=back_menu())
    await callback.answer()


@router.callback_query(F.data == "menu:inventory")
async def inventory_screen(callback: CallbackQuery, ctx: Ctx) -> None:
    summary = inventory.inventory_summary(ctx.session, ctx.workspace_id)
    products, _ = inventory.list_products(ctx.session, ctx.workspace_id, limit=8)
    lines = [
        "📦 <b>المخزون</b>",
        f"منتجات: {summary['total_products']} · نواقص: {summary['low_stock_count']} · نافد: {summary['out_of_stock_count']}",
        f"قيمة المخزون بالتكلفة: {summary['stock_value_cost']} {ctx.workspace.currency}",
        f"قيمة المخزون بالبيع: {summary['stock_value_sale']} {ctx.workspace.currency}",
        "",
    ]
    for product in products:
        lines.append(f"• {product.name}: {product.quantity} (حد أدنى {product.min_quantity})")
    if not products:
        lines.append("مفيش منتجات لسه. ضيف منتج من التطبيق أو اكتب: «ضيف منتج تيشيرت بـ 250».")
    await callback.message.edit_text("\n".join(lines), reply_markup=back_menu())
    await callback.answer()


@router.callback_query(F.data == "menu:customers")
async def customers_screen(callback: CallbackQuery, ctx: Ctx) -> None:
    items, total = crm.list_customers(ctx.session, ctx.workspace_id, limit=8)
    lines = [f"👥 <b>العملاء</b> ({total})", ""]
    for customer in items:
        lines.append(f"• {customer.name} — {customer.phone or 'بدون رقم'}")
    if not items:
        lines.append("مفيش عملاء مسجلين.")
    top = crm.top_customers(ctx.session, ctx.workspace_id, limit=3)
    if top:
        lines.append("\nأكتر ناس بتشتري:")
        lines.extend(f"• {row['name']}: {row['total']}" for row in top)
    await callback.message.edit_text("\n".join(lines), reply_markup=back_menu())
    await callback.answer()


@router.callback_query(F.data == "menu:orders")
async def orders_screen(callback: CallbackQuery, ctx: Ctx) -> None:
    items, total = orders.list_orders(ctx.session, ctx.workspace_id, limit=8)
    lines = [f"🚚 <b>الطلبات</b> ({total})", ""]
    for order in items:
        label = ORDER_STATUS_AR.get(OrderStatus(order.status), order.status)
        lines.append(f"• {order.order_number} — {label} — {order.total}")
    if not items:
        lines.append("مفيش طلبات لسه.")
    await callback.message.edit_text("\n".join(lines), reply_markup=back_menu())
    await callback.answer()


@router.callback_query(F.data == "menu:reports")
async def reports_screen(callback: CallbackQuery, ctx: Ctx) -> None:
    from datetime import timedelta

    from app.core.utils import utcnow

    end = utcnow()
    start = end - timedelta(days=30)
    profit = reports.profit_report(ctx.session, ctx.workspace_id, start, end)
    lines = [
        "📈 <b>تقرير آخر 30 يوم</b>",
        f"صافي الإيراد: {profit['net_revenue']}",
        f"تكلفة المبيعات: {profit['cogs']}",
        f"الربح الإجمالي: {profit['gross_profit']}",
        f"المصروفات: {profit['expenses']}",
        f"صافي الربح: {profit['net_profit']}",
        f"السيولة: {profit['cash_balance']}",
        f"مستحقات: {profit['receivables']}",
        "",
        "المصدر: قاعدة البيانات، الفترة من "
        f"{start.date()} إلى {end.date()}.",
    ]
    await callback.message.edit_text("\n".join(lines), reply_markup=back_menu())
    await callback.answer()


@router.callback_query(F.data == "menu:sales")
async def sales_screen(callback: CallbackQuery, ctx: Ctx) -> None:
    from app.services import sales as sales_service

    items, total = sales_service.list_sales(ctx.session, ctx.workspace_id, limit=8)
    lines = [f"🧾 <b>آخر المبيعات</b> ({total})", ""]
    for sale in items:
        lines.append(f"• {sale.sale_number} — {sale.total} — {sale.status}")
    if not items:
        lines.append("مفيش مبيعات لسه.")
    await callback.message.edit_text("\n".join(lines), reply_markup=back_menu())
    await callback.answer()


@router.callback_query(F.data == "menu:expenses")
async def expenses_screen(callback: CallbackQuery, ctx: Ctx) -> None:
    from app.bot.keyboards import InlineKeyboardMarkup, InlineKeyboardButton
    from app.services import finance

    items, total = finance.list_expenses(ctx.session, ctx.workspace_id, limit=5)
    total_amount = finance.expenses_total(ctx.session, ctx.workspace_id)
    lines = [f"💸 <b>المصروفات</b> — إجمالي {total_amount} {ctx.workspace.currency}", ""]
    for expense in items:
        lines.append(f"• {expense.amount} — {expense.description}")
    if not items:
        lines.append("مفيش مصروفات مسجلة.")
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="➕ سجل مصروف", callback_data="flow:expense:start"),
        InlineKeyboardButton(text="⬅️ القائمة", callback_data="menu:home"),
    ]])
    await callback.message.edit_text("\n".join(lines), reply_markup=keyboard)
    await callback.answer()
