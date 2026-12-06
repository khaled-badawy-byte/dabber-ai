"""Expenses and the money math shared by reports.

Revenue, receipts, gross profit, net profit, cash and receivables are kept
apart on purpose: mixing them is how small businesses end up believing they
made money they never collected.
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.core.utils import money, utcnow
from app.models.enums import PaymentDirection, PaymentMethod, PaymentReference, SaleStatus
from app.models.finance import Expense, ExpenseCategory
from app.models.sales import Payment, Sale
from app.services import audit, subscriptions

# Pending sales already moved the stock, so they count as revenue and as
# receivables. They are also reported separately so the mix stays visible.
EFFECTIVE_SALE_STATUSES = (
    SaleStatus.COMPLETED.value,
    SaleStatus.PARTIALLY_REFUNDED.value,
    SaleStatus.PENDING.value,
)


def list_expenses(
    session: Session, workspace_id: str, *, category_id: str | None = None,
    date_from: datetime | None = None, date_to: datetime | None = None,
    limit: int = 50, offset: int = 0,
) -> tuple[list[Expense], int]:
    conditions = [Expense.deleted_at.is_(None)]
    if category_id:
        conditions.append(Expense.category_id == category_id)
    if date_from:
        conditions.append(Expense.expense_date >= date_from)
    if date_to:
        conditions.append(Expense.expense_date <= date_to)
    rows = session.execute(
        select(Expense).where(Expense.workspace_id == workspace_id).where(*conditions)
        .order_by(Expense.expense_date.desc()).limit(limit).offset(offset)
    ).scalars().all()
    total = session.execute(
        select(func.count()).select_from(Expense).where(Expense.workspace_id == workspace_id)
        .where(*conditions)
    ).scalar_one()
    return list(rows), int(total)


def create_expense(
    session: Session, workspace_id: str, *, user_id: str | None, amount,
    description: str = "", category_id: str | None = None, supplier_id: str | None = None,
    expense_date: datetime | None = None, payment_method: str = PaymentMethod.CASH.value,
    notes: str | None = None, receipt_url: str | None = None,
) -> Expense:
    subscriptions.ensure_active(session, workspace_id)
    value = money(amount)
    if value <= 0:
        raise ValidationError("قيمة المصروف لازم تكون أكبر من صفر")
    if category_id:
        if not session.execute(
            select(ExpenseCategory).where(
                ExpenseCategory.workspace_id == workspace_id, ExpenseCategory.id == category_id
            )
        ).scalar_one_or_none():
            raise NotFoundError("تصنيف المصروف غير موجود")
    expense = Expense(
        workspace_id=workspace_id,
        category_id=category_id,
        supplier_id=supplier_id,
        amount=value,
        description=(description or "").strip()[:255],
        expense_date=expense_date or utcnow(),
        payment_method=payment_method,
        notes=notes,
        receipt_url=receipt_url,
        created_by=user_id,
    )
    session.add(expense)
    session.flush()
    audit.record(
        session, workspace_id=workspace_id, user_id=user_id, action="create",
        entity_type="expense", entity_id=expense.id,
        after={"amount": value, "description": expense.description},
    )
    return expense


def get_expense(session: Session, workspace_id: str, expense_id: str) -> Expense:
    expense = session.execute(
        select(Expense).where(
            Expense.workspace_id == workspace_id,
            Expense.id == expense_id,
            Expense.deleted_at.is_(None),
        )
    ).scalar_one_or_none()
    if expense is None:
        raise NotFoundError("المصروف غير موجود")
    return expense


def update_expense(
    session: Session, workspace_id: str, expense_id: str, *, user_id: str | None, **values
) -> Expense:
    subscriptions.ensure_active(session, workspace_id)
    expense = get_expense(session, workspace_id, expense_id)
    before = {"amount": expense.amount, "description": expense.description}
    if values.get("amount") is not None:
        amount = money(values["amount"])
        if amount <= 0:
            raise ValidationError("قيمة المصروف لازم تكون أكبر من صفر")
        expense.amount = amount
    for key in ("description", "category_id", "supplier_id", "payment_method", "notes"):
        if values.get(key) is not None:
            setattr(expense, key, values[key])
    if values.get("expense_date") is not None:
        expense.expense_date = values["expense_date"]
    session.flush()
    audit.record(
        session, workspace_id=workspace_id, user_id=user_id, action="update",
        entity_type="expense", entity_id=expense.id, before=before,
        after={"amount": expense.amount, "description": expense.description},
    )
    return expense


def delete_expense(session: Session, workspace_id: str, expense_id: str, *, user_id: str | None) -> None:
    subscriptions.ensure_active(session, workspace_id)
    expense = get_expense(session, workspace_id, expense_id)
    expense.deleted_at = utcnow()
    session.flush()
    audit.record(
        session, workspace_id=workspace_id, user_id=user_id, action="delete",
        entity_type="expense", entity_id=expense.id, before={"amount": expense.amount},
    )


def list_categories(session: Session, workspace_id: str) -> list[ExpenseCategory]:
    return list(
        session.execute(
            select(ExpenseCategory).where(ExpenseCategory.workspace_id == workspace_id)
            .order_by(ExpenseCategory.is_system.desc(), ExpenseCategory.name)
        ).scalars().all()
    )


def create_category(session: Session, workspace_id: str, name: str) -> ExpenseCategory:
    name = (name or "").strip()
    if not name:
        raise ValidationError("اسم التصنيف مطلوب")
    if session.execute(
        select(ExpenseCategory).where(
            ExpenseCategory.workspace_id == workspace_id, ExpenseCategory.name == name
        )
    ).scalar_one_or_none():
        raise ConflictError("التصنيف موجود بالفعل")
    category = ExpenseCategory(workspace_id=workspace_id, name=name, is_system=False)
    session.add(category)
    session.flush()
    return category


def expenses_total(
    session: Session, workspace_id: str, start: datetime | None = None, end: datetime | None = None
) -> Decimal:
    stmt = select(func.coalesce(func.sum(Expense.amount), 0)).where(
        Expense.workspace_id == workspace_id, Expense.deleted_at.is_(None)
    )
    if start:
        stmt = stmt.where(Expense.expense_date >= start)
    if end:
        stmt = stmt.where(Expense.expense_date <= end)
    return money(session.execute(stmt).scalar_one() or 0)


def expenses_by_category(
    session: Session, workspace_id: str, start: datetime | None = None, end: datetime | None = None
) -> list[dict]:
    stmt = (
        select(ExpenseCategory.name, func.coalesce(func.sum(Expense.amount), 0))
        .join(Expense, Expense.category_id == ExpenseCategory.id, isouter=True)
        .where(ExpenseCategory.workspace_id == workspace_id)
        .group_by(ExpenseCategory.name)
        .order_by(func.coalesce(func.sum(Expense.amount), 0).desc())
    )
    rows = session.execute(stmt).all()
    return [{"category": name, "amount": money(total or 0)} for name, total in rows]


def period_totals(
    session: Session, workspace_id: str, start: datetime, end: datetime
) -> dict:
    """The single source of truth for money numbers used by every report."""
    sales = session.execute(
        select(Sale).where(
            Sale.workspace_id == workspace_id,
            Sale.sale_date >= start,
            Sale.sale_date <= end,
            Sale.status.in_(EFFECTIVE_SALE_STATUSES),
        )
    ).scalars().all()

    gross_revenue = Decimal("0.00")
    refunded = Decimal("0.00")
    cogs_recorded = Decimal("0.00")
    for sale in sales:
        gross_revenue += sale.total or Decimal("0")
        refunded += sale.refunded_amount or Decimal("0")
        cogs_recorded += sale.cogs or Decimal("0")

    gross_revenue = money(gross_revenue)
    refunded = money(refunded)
    net_revenue = money(gross_revenue - refunded)
    # COGS is scaled by the refunded share; refunds do not carry their own COGS row.
    cogs = money(
        cogs_recorded * (net_revenue / gross_revenue) if gross_revenue > 0 else Decimal("0")
    )
    gross_profit = money(net_revenue - cogs)
    expenses = expenses_total(session, workspace_id, start, end)
    net_profit = money(gross_profit - expenses)

    cash_in = money(
        session.execute(
            select(func.coalesce(func.sum(Payment.amount), 0)).where(
                Payment.workspace_id == workspace_id,
                Payment.direction == PaymentDirection.IN.value,
                Payment.paid_at >= start,
                Payment.paid_at <= end,
            )
        ).scalar_one() or 0
    )
    cash_out = money(
        session.execute(
            select(func.coalesce(func.sum(Payment.amount), 0)).where(
                Payment.workspace_id == workspace_id,
                Payment.direction == PaymentDirection.OUT.value,
                Payment.paid_at >= start,
                Payment.paid_at <= end,
            )
        ).scalar_one() or 0
    )
    receivables = money(
        sum(
            (sale.total or Decimal("0")) - (sale.paid_amount or Decimal("0"))
            for sale in sales
            if (sale.total or 0) > (sale.paid_amount or 0)
        )
    )

    pending = [s for s in sales if s.status == SaleStatus.PENDING.value]
    return {
        "sales_count": len(sales),
        "pending_count": len(pending),
        "pending_revenue": money(sum((s.total or Decimal("0")) for s in pending)),
        "gross_revenue": gross_revenue,
        "refunds": refunded,
        "net_revenue": net_revenue,
        "cogs": cogs,
        "gross_profit": gross_profit,
        "expenses": expenses,
        "net_profit": net_profit,
        "cash_in": cash_in,
        "cash_out": cash_out,
        "cash_balance": money(cash_in - cash_out - expenses),
        "receivables": receivables,
        "method": (
            "صافي الإيراد = إجمالي المبيعات ناقص المرتجعات. تكلفة المبيعات محسوبة "
            "بتكلفة كل منتج وقت البيع ومعدّلة بنسبة المرتجع. صافي الربح = الربح الإجمالي "
            "ناقص المصروفات المسجلة. السيولة = المقبوضات ناقص المدفوعات والمصروفات. "
            "المستحقات = مبيعات لم تُحصّل بالكامل."
        ),
    }
