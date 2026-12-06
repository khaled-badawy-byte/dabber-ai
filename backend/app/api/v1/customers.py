"""Customers and suppliers."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.api.deps import require
from app.core.permissions import Permission
from app.schemas.business import (
    CustomerIn,
    CustomerOut,
    CustomerUpdateIn,
    SupplierIn,
    SupplierOut,
)
from app.services import crm
from app.services.context import Ctx

router = APIRouter(tags=["crm"])


@router.get("/customers")
def list_customers(
    q: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: Ctx = Depends(require(Permission.CUSTOMER_READ)),
) -> dict:
    items, total = crm.list_customers(ctx.session, ctx.workspace_id, q=q, limit=limit, offset=offset)
    return {
        "items": [CustomerOut.model_validate(c) for c in items],
        "total": total, "limit": limit, "offset": offset,
    }


@router.get("/customers/top")
def top_customers(limit: int = Query(default=5, ge=1, le=50), ctx: Ctx = Depends(require(Permission.CUSTOMER_READ))) -> dict:
    return {"items": crm.top_customers(ctx.session, ctx.workspace_id, limit=limit)}


@router.post("/customers", response_model=CustomerOut, status_code=201)
def create_customer(payload: CustomerIn, ctx: Ctx = Depends(require(Permission.CUSTOMER_WRITE))):
    customer = crm.create_customer(
        ctx.session, ctx.workspace_id, user_id=ctx.user_id, **payload.model_dump()
    )
    return CustomerOut.model_validate(customer)


@router.get("/customers/{customer_id}", response_model=CustomerOut)
def get_customer(customer_id: str, ctx: Ctx = Depends(require(Permission.CUSTOMER_READ))):
    return CustomerOut.model_validate(crm.get_customer(ctx.session, ctx.workspace_id, customer_id))


@router.get("/customers/{customer_id}/stats")
def customer_stats(customer_id: str, ctx: Ctx = Depends(require(Permission.CUSTOMER_READ))) -> dict:
    stats = crm.customer_stats(ctx.session, ctx.workspace_id, customer_id)
    return {
        "customer": CustomerOut.model_validate(stats["customer"]),
        "total_purchases": str(stats["total_purchases"]),
        "orders_count": stats["orders_count"],
        "sales_count": stats["sales_count"],
        "due_balance": str(stats["due_balance"]),
        "last_purchase_at": stats["last_purchase_at"],
        "recent_sales": [
            {"id": s.id, "sale_number": s.sale_number, "total": str(s.total), "sale_date": s.sale_date}
            for s in stats["recent_sales"]
        ],
    }


@router.patch("/customers/{customer_id}", response_model=CustomerOut)
def update_customer(
    customer_id: str, payload: CustomerUpdateIn,
    ctx: Ctx = Depends(require(Permission.CUSTOMER_WRITE)),
):
    customer = crm.update_customer(
        ctx.session, ctx.workspace_id, customer_id, user_id=ctx.user_id,
        **payload.model_dump(exclude_unset=True),
    )
    return CustomerOut.model_validate(customer)


@router.delete("/customers/{customer_id}")
def delete_customer(customer_id: str, ctx: Ctx = Depends(require(Permission.CUSTOMER_WRITE))) -> dict:
    crm.delete_customer(ctx.session, ctx.workspace_id, customer_id, user_id=ctx.user_id)
    return {"ok": True}


@router.get("/suppliers")
def list_suppliers(
    q: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: Ctx = Depends(require(Permission.SUPPLIER_READ)),
) -> dict:
    items, total = crm.list_suppliers(ctx.session, ctx.workspace_id, q=q, limit=limit, offset=offset)
    return {
        "items": [SupplierOut.model_validate(s) for s in items],
        "total": total, "limit": limit, "offset": offset,
    }


@router.post("/suppliers", response_model=SupplierOut, status_code=201)
def create_supplier(payload: SupplierIn, ctx: Ctx = Depends(require(Permission.SUPPLIER_WRITE))):
    supplier = crm.create_supplier(
        ctx.session, ctx.workspace_id, user_id=ctx.user_id, **payload.model_dump()
    )
    return SupplierOut.model_validate(supplier)


@router.get("/suppliers/{supplier_id}/stats")
def supplier_stats(supplier_id: str, ctx: Ctx = Depends(require(Permission.SUPPLIER_READ))) -> dict:
    stats = crm.supplier_stats(ctx.session, ctx.workspace_id, supplier_id)
    return {
        "supplier": SupplierOut.model_validate(stats["supplier"]),
        "purchases_total": str(stats["purchases_total"]),
        "payable_balance": str(stats["payable_balance"]),
        "products_count": stats["products_count"],
    }
