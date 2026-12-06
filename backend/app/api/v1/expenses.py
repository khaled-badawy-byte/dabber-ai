"""Expenses and expense categories."""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query

from app.api.deps import require
from app.core.permissions import Permission
from app.schemas.business import (
    CategoryIn,
    ExpenseCategoryOut,
    ExpenseIn,
    ExpenseOut,
    ExpenseUpdateIn,
)
from app.services import finance
from app.services.context import Ctx

router = APIRouter(tags=["expenses"])


@router.get("/expenses")
def list_expenses(
    category_id: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: Ctx = Depends(require(Permission.EXPENSE_READ)),
) -> dict:
    items, total = finance.list_expenses(
        ctx.session, ctx.workspace_id, category_id=category_id,
        date_from=date_from, date_to=date_to, limit=limit, offset=offset,
    )
    return {
        "items": [ExpenseOut.model_validate(e) for e in items],
        "total": total, "limit": limit, "offset": offset,
    }


@router.post("/expenses", response_model=ExpenseOut, status_code=201)
def create_expense(payload: ExpenseIn, ctx: Ctx = Depends(require(Permission.EXPENSE_WRITE))):
    expense = finance.create_expense(
        ctx.session, ctx.workspace_id, user_id=ctx.user_id, **payload.model_dump()
    )
    return ExpenseOut.model_validate(expense)


@router.patch("/expenses/{expense_id}", response_model=ExpenseOut)
def update_expense(
    expense_id: str, payload: ExpenseUpdateIn,
    ctx: Ctx = Depends(require(Permission.EXPENSE_WRITE)),
):
    expense = finance.update_expense(
        ctx.session, ctx.workspace_id, expense_id, user_id=ctx.user_id,
        **payload.model_dump(exclude_unset=True),
    )
    return ExpenseOut.model_validate(expense)


@router.delete("/expenses/{expense_id}")
def delete_expense(expense_id: str, ctx: Ctx = Depends(require(Permission.EXPENSE_WRITE))) -> dict:
    finance.delete_expense(ctx.session, ctx.workspace_id, expense_id, user_id=ctx.user_id)
    return {"ok": True}


@router.get("/expense-categories", response_model=list[ExpenseCategoryOut])
def list_expense_categories(ctx: Ctx = Depends(require(Permission.EXPENSE_READ))):
    return [
        ExpenseCategoryOut.model_validate(c)
        for c in finance.list_categories(ctx.session, ctx.workspace_id)
    ]


@router.post("/expense-categories", response_model=ExpenseCategoryOut, status_code=201)
def create_expense_category(payload: CategoryIn, ctx: Ctx = Depends(require(Permission.EXPENSE_WRITE))):
    return ExpenseCategoryOut.model_validate(
        finance.create_category(ctx.session, ctx.workspace_id, payload.name)
    )
