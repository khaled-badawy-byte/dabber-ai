"""Guided flows: record a sale, record an expense."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.bot.keyboards import back_menu, categories_picker, confirm_cancel, products_picker
from app.bot.states import ExpenseFlow, SaleFlow
from app.core.utils import parse_amount
from app.services import finance, inventory, sales
from app.services.context import Ctx

router = Router()


@router.callback_query(F.data.in_({"menu:sale", "flow:sale:start"}))
async def start_sale(callback: CallbackQuery, state: FSMContext, ctx: Ctx) -> None:
    products, _ = inventory.list_products(ctx.session, ctx.workspace_id, limit=10)
    if not products:
        await callback.message.edit_text(
            "مفيش منتجات. ضيف منتج الأول (من التطبيق أو اكتب للمساعد: «ضيف منتج تيشيرت بـ 250»).",
            reply_markup=back_menu(),
        )
        await callback.answer()
        return
    await state.set_state(SaleFlow.choosing_product)
    await callback.message.edit_text(
        "اختار المنتج اللي اتباع:", reply_markup=products_picker(products, "sale:pick")
    )
    await callback.answer()


@router.callback_query(SaleFlow.choosing_product, F.data.startswith("sale:pick:"))
async def choose_product(callback: CallbackQuery, state: FSMContext, ctx: Ctx) -> None:
    product_id = callback.data.split(":", 2)[2]
    product = inventory.get_product(ctx.session, ctx.workspace_id, product_id)
    await state.update_data(product_id=product.id, product_name=product.name,
                            unit_price=str(product.sale_price))
    await state.set_state(SaleFlow.entering_quantity)
    await callback.message.edit_text(
        f"{product.name} — السعر {product.sale_price} {ctx.workspace.currency}\n"
        f"المتاح: {product.quantity}\n\nاكتب الكمية اللي اتباعت (أو /cancel للرجوع).",
        reply_markup=back_menu(),
    )
    await callback.answer()


@router.message(SaleFlow.entering_quantity)
async def enter_quantity(message: Message, state: FSMContext, ctx: Ctx) -> None:
    try:
        quantity = parse_amount(message.text or "")
    except InvalidOperation:
        await message.answer("الكمية لازم تكون رقم. جرّب تاني أو /cancel.")
        return
    if quantity <= 0:
        await message.answer("الكمية لازم تكون أكبر من صفر.")
        return
    data = await state.get_data()
    unit_price = Decimal(data["unit_price"])
    total = unit_price * quantity
    await state.update_data(quantity=str(quantity))
    await state.set_state(SaleFlow.confirming)
    await message.answer(
        f"ملخص البيعة:\n"
        f"• {data['product_name']} × {quantity}\n"
        f"• سعر الوحدة: {unit_price} {ctx.workspace.currency}\n"
        f"• الإجمالي: {total} {ctx.workspace.currency}\n\n"
        "أسجلها؟",
        reply_markup=confirm_cancel("sale:confirm", "sale:cancel"),
    )


@router.callback_query(SaleFlow.confirming, F.data == "sale:confirm")
async def confirm_sale(callback: CallbackQuery, state: FSMContext, ctx: Ctx) -> None:
    data = await state.get_data()
    result = sales.create_sale(
        ctx.session,
        workspace=ctx.workspace,
        user_id=ctx.user_id,
        role=ctx.role,
        items=[{"product_id": data["product_id"], "quantity": Decimal(data["quantity"])}],
        notes="من بوت تليجرام",
    )
    await state.clear()
    product = inventory.get_product(ctx.session, ctx.workspace_id, data["product_id"])
    await callback.message.edit_text(
        f"✅ تم تسجيل البيعة <b>{result.sale.sale_number}</b>\n"
        f"الإجمالي: {result.sale.total} {ctx.workspace.currency}\n"
        f"الفاتورة: {result.invoice.invoice_number}\n"
        f"باقي في المخزن: {product.quantity}",
        reply_markup=back_menu(),
    )
    await callback.answer("تم التسجيل")


@router.callback_query(SaleFlow.confirming, F.data == "sale:cancel")
async def cancel_sale_flow(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text("تمام، مفيش حاجة اتسجلت.", reply_markup=back_menu())
    await callback.answer()


@router.callback_query(F.data == "flow:expense:start")
async def start_expense(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(ExpenseFlow.entering_amount)
    await callback.message.edit_text(
        "اكتب قيمة المصروف بالأرقام (مثال: 350):", reply_markup=back_menu()
    )
    await callback.answer()


@router.message(ExpenseFlow.entering_amount)
async def expense_amount(message: Message, state: FSMContext) -> None:
    try:
        amount = parse_amount(message.text or "")
    except InvalidOperation:
        await message.answer("المبلغ لازم يكون رقم.")
        return
    if amount <= 0:
        await message.answer("المبلغ لازم يكون أكبر من صفر.")
        return
    await state.update_data(amount=str(amount))
    await state.set_state(ExpenseFlow.entering_description)
    await message.answer("اكتب وصف قصير للمصروف (مثال: فاتورة كهرباء):")


@router.message(ExpenseFlow.entering_description)
async def expense_description(message: Message, state: FSMContext, ctx: Ctx) -> None:
    await state.update_data(description=(message.text or "")[:255])
    await state.set_state(ExpenseFlow.choosing_category)
    categories = finance.list_categories(ctx.session, ctx.workspace_id)
    await message.answer("اختار التصنيف:", reply_markup=categories_picker(categories))


@router.callback_query(ExpenseFlow.choosing_category, F.data.startswith("expcat:"))
async def expense_category(callback: CallbackQuery, state: FSMContext, ctx: Ctx) -> None:
    raw = callback.data.split(":", 1)[1]
    category_id = None if raw == "none" else raw
    data = await state.get_data()
    expense = finance.create_expense(
        ctx.session, ctx.workspace_id, user_id=ctx.user_id,
        amount=Decimal(data["amount"]), description=data.get("description", ""),
        category_id=category_id,
    )
    await state.clear()
    await callback.message.edit_text(
        f"✅ تم تسجيل مصروف {expense.amount} {ctx.workspace.currency} — {expense.description}",
        reply_markup=back_menu(),
    )
    await callback.answer("تم")
