"""Orders and their status timeline."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.api.deps import require
from app.core.permissions import Permission
from app.schemas.business import OrderCreateIn, OrderOut, OrderStatusIn, OrderUpdateIn
from app.services import orders
from app.services.context import Ctx

router = APIRouter(prefix="/orders", tags=["orders"])


@router.get("")
def list_orders(
    status: str | None = None,
    customer_id: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: Ctx = Depends(require(Permission.ORDER_READ)),
) -> dict:
    items, total = orders.list_orders(
        ctx.session, ctx.workspace_id, status=status, customer_id=customer_id,
        limit=limit, offset=offset,
    )
    return {
        "items": [OrderOut.model_validate(o) for o in items],
        "total": total, "limit": limit, "offset": offset,
    }


@router.post("", response_model=OrderOut, status_code=201)
def create_order(payload: OrderCreateIn, ctx: Ctx = Depends(require(Permission.ORDER_WRITE))):
    order = orders.create_order(
        ctx.session, ctx.workspace_id, user_id=ctx.user_id,
        items=[item.model_dump() for item in payload.items],
        customer_id=payload.customer_id,
        discount_amount=payload.discount_amount,
        shipping_fee=payload.shipping_fee,
        delivery_address=payload.delivery_address,
        shipping_company=payload.shipping_company,
        tracking_number=payload.tracking_number,
        expected_delivery_at=payload.expected_delivery_at,
        notes=payload.notes,
    )
    return OrderOut.model_validate(order)


@router.get("/{order_id}", response_model=OrderOut)
def get_order(order_id: str, ctx: Ctx = Depends(require(Permission.ORDER_READ))):
    return OrderOut.model_validate(orders.get_order(ctx.session, ctx.workspace_id, order_id))


@router.patch("/{order_id}", response_model=OrderOut)
def update_order(
    order_id: str, payload: OrderUpdateIn,
    ctx: Ctx = Depends(require(Permission.ORDER_WRITE)),
):
    order = orders.update_order(
        ctx.session, ctx.workspace_id, order_id, user_id=ctx.user_id,
        **payload.model_dump(exclude_unset=True),
    )
    return OrderOut.model_validate(order)


@router.post("/{order_id}/status", response_model=OrderOut)
def change_status(
    order_id: str, payload: OrderStatusIn,
    ctx: Ctx = Depends(require(Permission.ORDER_WRITE)),
):
    order = orders.update_status(
        ctx.session, ctx.workspace_id, order_id, new_status=payload.status,
        user_id=ctx.user_id, note=payload.note,
    )
    return OrderOut.model_validate(order)
