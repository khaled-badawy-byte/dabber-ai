"""Reporting: dashboard, sales, profit and inventory.

Every number here comes from rows in the database. Nothing is estimated
silently; when a figure depends on an assumption the report says so.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.utils import money, utcnow
from app.models.catalog import Product
from app.models.enums import OrderStatus, SaleStatus
from app.models.finance import Expense
from app.models.orders import Order
from app.models.sales import Sale, SaleItem
from app.services import finance, inventory


def _day_bounds(day: date) -> tuple[datetime, datetime]:
    start = datetime(day.year, day.month, day.day)
    return start, start + timedelta(days=1)


def _month_bounds(day: date) -> tuple[datetime, datetime]:
    start = datetime(day.year, day.month, 1)
    end = datetime(day.year + (day.month == 12), (day.month % 12) + 1, 1)
    return start, end


def dashboard(session: Session, workspace_id: str) -> dict:
    today = utcnow().date()
    day_start, day_end = _day_bounds(today)
    month_start, month_end = _month_bounds(today)
    prev_month_end = month_start
    prev_month_start = _month_bounds((month_start - timedelta(days=1)).date())[0]

    today_sales = session.execute(
        select(func.count(), func.coalesce(func.sum(Sale.total), 0)).where(
            Sale.workspace_id == workspace_id,
            Sale.sale_date >= day_start,
            Sale.sale_date < day_end,
            Sale.status.in_([SaleStatus.COMPLETED.value, SaleStatus.PARTIALLY_REFUNDED.value]),
        )
    ).one()

    month = finance.period_totals(session, workspace_id, month_start, month_end)
    prev_month = finance.period_totals(session, workspace_id, prev_month_start, prev_month_end)

    orders_open = session.execute(
        select(func.count()).select_from(Order).where(
            Order.workspace_id == workspace_id,
            Order.status.notin_([OrderStatus.DELIVERED.value, OrderStatus.CANCELLED.value,
                                 OrderStatus.RETURNED.value]),
        )
    ).scalar_one()

    products_count = session.execute(
        select(func.count()).select_from(Product).where(
            Product.workspace_id == workspace_id, Product.deleted_at.is_(None)
        )
    ).scalar_one()
    low_stock = session.execute(
        select(func.count()).select_from(Product).where(
            Product.workspace_id == workspace_id,
            Product.deleted_at.is_(None),
            Product.quantity <= Product.min_quantity,
        )
    ).scalar_one()

    chart_start = day_start - timedelta(days=13)
    rows = session.execute(
        select(
            func.date(Sale.sale_date).label("day"),
            func.coalesce(func.sum(Sale.total), 0).label("total"),
            func.count(Sale.id).label("count"),
        )
        .where(
            Sale.workspace_id == workspace_id,
            Sale.sale_date >= chart_start,
            Sale.status.in_([SaleStatus.COMPLETED.value, SaleStatus.PARTIALLY_REFUNDED.value]),
        )
        .group_by(func.date(Sale.sale_date))
    ).all()
    by_day = {str(day): (money(total), int(count)) for day, total, count in rows}
    series = []
    for offset in range(14):
        d = (chart_start + timedelta(days=offset)).date()
        total, count = by_day.get(str(d), (Decimal("0.00"), 0))
        series.append({"date": d.isoformat(), "total": total, "sales_count": count})

    recent_sales = session.execute(
        select(Sale).where(Sale.workspace_id == workspace_id)
        .order_by(Sale.sale_date.desc()).limit(5)
    ).scalars().all()
    recent_expenses = session.execute(
        select(Expense).where(
            Expense.workspace_id == workspace_id, Expense.deleted_at.is_(None)
        ).order_by(Expense.expense_date.desc()).limit(5)
    ).scalars().all()

    growth = None
    if prev_month["net_revenue"] > 0:
        growth = money(
            (month["net_revenue"] - prev_month["net_revenue"]) / prev_month["net_revenue"] * 100
        )

    return {
        "today": {
            "sales_count": int(today_sales[0]),
            "sales_total": money(today_sales[1] or 0),
        },
        "period": {
            "label": f"{month_start.date()} → {(month_end - timedelta(days=1)).date()}",
            "net_revenue": month["net_revenue"],
            "gross_profit": month["gross_profit"],
            "net_profit": month["net_profit"],
            "expenses": month["expenses"],
        },
        "comparison": {
            "previous_period_revenue": prev_month["net_revenue"],
            "revenue_change_percent": growth,
        },
        "orders_open": int(orders_open),
        "products_count": int(products_count),
        "low_stock_count": int(low_stock),
        "sales_series": series,
        "recent_sales": [
            {"id": s.id, "sale_number": s.sale_number, "total": money(s.total),
             "sale_date": s.sale_date, "status": s.status}
            for s in recent_sales
        ],
        "recent_expenses": [
            {"id": e.id, "amount": money(e.amount), "description": e.description,
             "expense_date": e.expense_date}
            for e in recent_expenses
        ],
        "method": "الأرقام من قاعدة البيانات مباشرة. الفترة = الشهر الحالي، والمقارنة مع الشهر السابق.",
    }


def sales_report(
    session: Session, workspace_id: str, start: datetime, end: datetime
) -> dict:
    totals = finance.period_totals(session, workspace_id, start, end)
    rows = session.execute(
        select(
            func.date(Sale.sale_date).label("day"),
            func.coalesce(func.sum(Sale.total), 0),
            func.coalesce(func.sum(Sale.refunded_amount), 0),
            func.count(Sale.id),
        )
        .where(
            Sale.workspace_id == workspace_id,
            Sale.sale_date >= start,
            Sale.sale_date <= end,
            Sale.status.in_([SaleStatus.COMPLETED.value, SaleStatus.PARTIALLY_REFUNDED.value]),
        )
        .group_by(func.date(Sale.sale_date))
        .order_by(func.date(Sale.sale_date))
    ).all()
    by_day = [
        {"date": str(day), "gross": money(gross), "refunds": money(refunds), "count": int(count)}
        for day, gross, refunds, count in rows
    ]

    top_products = session.execute(
        select(
            SaleItem.product_name,
            func.coalesce(func.sum(SaleItem.quantity), 0),
            func.coalesce(func.sum(SaleItem.line_total), 0),
        )
        .join(Sale, Sale.id == SaleItem.sale_id)
        .where(
            Sale.workspace_id == workspace_id,
            Sale.sale_date >= start,
            Sale.sale_date <= end,
            Sale.status.in_([SaleStatus.COMPLETED.value, SaleStatus.PARTIALLY_REFUNDED.value]),
        )
        .group_by(SaleItem.product_name)
        .order_by(func.coalesce(func.sum(SaleItem.line_total), 0).desc())
        .limit(10)
    ).all()

    by_method = session.execute(
        select(Sale.payment_method, func.coalesce(func.sum(Sale.total), 0), func.count(Sale.id))
        .where(
            Sale.workspace_id == workspace_id,
            Sale.sale_date >= start,
            Sale.sale_date <= end,
            Sale.status.in_([SaleStatus.COMPLETED.value, SaleStatus.PARTIALLY_REFUNDED.value]),
        )
        .group_by(Sale.payment_method)
    ).all()

    return {
        "period": {"start": start, "end": end},
        "totals": totals,
        "by_day": by_day,
        "top_products": [
            {"name": name, "quantity": quantity, "revenue": money(revenue)}
            for name, quantity, revenue in top_products
        ],
        "by_payment_method": [
            {"method": method, "total": money(total), "count": int(count)}
            for method, total, count in by_method
        ],
        "method": totals["method"],
    }


def profit_report(session: Session, workspace_id: str, start: datetime, end: datetime) -> dict:
    totals = finance.period_totals(session, workspace_id, start, end)
    return {
        "period": {"start": start, "end": end},
        **{k: v for k, v in totals.items() if k != "method"},
        "expenses_by_category": finance.expenses_by_category(session, workspace_id, start, end),
        "method": totals["method"],
        "notes": [
            "المستحقات مش داخلة في السيولة، لأنها فلوس لسه ماوصلتش.",
            "المصروفات تُحسب من المصروفات المسجلة فعليًا في الفترة.",
        ],
    }


def inventory_report(session: Session, workspace_id: str) -> dict:
    summary = inventory.inventory_summary(session, workspace_id)
    return {**summary, "method": "الكميات والقيم من أرصدة المنتجات الحالية وتكلفة/سعر البيع المسجلين."}


def monthly_comparison(session: Session, workspace_id: str, months: int = 6) -> list[dict]:
    today = utcnow().date()
    out = []
    cursor = today.replace(day=1)
    for _ in range(months):
        start, end = _month_bounds(cursor)
        totals = finance.period_totals(session, workspace_id, start, end)
        out.append({
            "month": start.strftime("%Y-%m"),
            "net_revenue": totals["net_revenue"],
            "net_profit": totals["net_profit"],
            "expenses": totals["expenses"],
        })
        cursor = (start - timedelta(days=1)).date()
    return list(reversed(out))
