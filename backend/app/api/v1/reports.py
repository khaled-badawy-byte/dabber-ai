"""Dashboard and financial reports."""
from __future__ import annotations

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Query

from app.api.deps import require
from app.core.permissions import Permission
from app.core.utils import utcnow
from app.services import finance, reports
from app.services.context import Ctx

router = APIRouter(prefix="/reports", tags=["reports"])


def _range(date_from: datetime | None, date_to: datetime | None, days: int = 30):
    end = date_to or utcnow()
    start = date_from or (end - timedelta(days=days))
    return start, end


def _jsonable(value):
    from decimal import Decimal

    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_jsonable(v) for v in value]
    if isinstance(value, datetime):
        return value.isoformat()
    return value


@router.get("/dashboard")
def dashboard(ctx: Ctx = Depends(require(Permission.REPORT_READ))) -> dict:
    return _jsonable(reports.dashboard(ctx.session, ctx.workspace_id))


@router.get("/sales")
def sales_report(
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    days: int = Query(default=30, ge=1, le=365),
    ctx: Ctx = Depends(require(Permission.REPORT_READ)),
) -> dict:
    start, end = _range(date_from, date_to, days)
    return _jsonable(reports.sales_report(ctx.session, ctx.workspace_id, start, end))


@router.get("/profit")
def profit_report(
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    days: int = Query(default=30, ge=1, le=365),
    ctx: Ctx = Depends(require(Permission.REPORT_READ)),
) -> dict:
    start, end = _range(date_from, date_to, days)
    return _jsonable(reports.profit_report(ctx.session, ctx.workspace_id, start, end))


@router.get("/inventory")
def inventory_report(ctx: Ctx = Depends(require(Permission.REPORT_READ))) -> dict:
    return _jsonable(reports.inventory_report(ctx.session, ctx.workspace_id))


@router.get("/monthly")
def monthly(
    months: int = Query(default=6, ge=1, le=24),
    ctx: Ctx = Depends(require(Permission.REPORT_READ)),
) -> dict:
    return {"items": _jsonable(reports.monthly_comparison(ctx.session, ctx.workspace_id, months))}


@router.get("/expenses")
def expenses_breakdown(
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    days: int = Query(default=30, ge=1, le=365),
    ctx: Ctx = Depends(require(Permission.EXPENSE_READ)),
) -> dict:
    start, end = _range(date_from, date_to, days)
    return {
        "items": _jsonable(
            finance.expenses_by_category(ctx.session, ctx.workspace_id, start, end)
        ),
        "total": str(finance.expenses_total(ctx.session, ctx.workspace_id, start, end)),
    }
