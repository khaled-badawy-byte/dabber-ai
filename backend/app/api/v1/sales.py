"""Sales, refunds, cancellation and invoice PDF."""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query, Response
from fastapi.responses import JSONResponse

from app.api.deps import get_ctx, require
from app.core.errors import ValidationError
from app.core.permissions import Permission
from app.schemas.business import (
    CancelIn,
    RefundIn,
    SaleCreateIn,
    SaleOut,
)
from app.services import audit, idempotency, invoices, sales
from app.services.context import Ctx

router = APIRouter(prefix="/sales", tags=["sales"])


@router.get("")
def list_sales(
    status: str | None = None,
    customer_id: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: Ctx = Depends(require(Permission.SALE_READ)),
) -> dict:
    items, total = sales.list_sales(
        ctx.session, ctx.workspace_id, status=status, customer_id=customer_id,
        date_from=date_from, date_to=date_to, limit=limit, offset=offset,
    )
    return {
        "items": [SaleOut.model_validate(s) for s in items],
        "total": total, "limit": limit, "offset": offset,
    }


@router.post("", status_code=201)
def create_sale(payload: SaleCreateIn, ctx: Ctx = Depends(require(Permission.SALE_WRITE))):
    if payload.idempotency_key:
        existing = idempotency.find(ctx.session, ctx.workspace_id, payload.idempotency_key)
        if existing and existing.response:
            return JSONResponse(
                status_code=existing.status_code, content=existing.response,
                headers={"X-Idempotent-Replayed": "true"},
            )
    result = sales.create_sale(
        ctx.session,
        workspace=ctx.workspace,
        user_id=ctx.user_id,
        role=ctx.role,
        items=[item.model_dump() for item in payload.items],
        discount_amount=payload.discount_amount,
        shipping_amount=payload.shipping_amount,
        payment_method=payload.payment_method,
        customer_id=payload.customer_id,
        status=payload.status,
        paid_amount=payload.paid_amount,
        sale_date=payload.sale_date,
        notes=payload.notes,
    )
    data = sales.serialize_sale(result.sale, result.invoice)
    if payload.idempotency_key:
        idempotency.remember(
            ctx.session, workspace_id=ctx.workspace_id, key=payload.idempotency_key,
            endpoint="POST /sales", payload=payload.model_dump(mode="json"),
            response=data, status_code=201,
        )
    return data


@router.get("/{sale_id}", response_model=SaleOut)
def get_sale(sale_id: str, ctx: Ctx = Depends(require(Permission.SALE_READ))):
    return SaleOut.model_validate(sales.get_sale(ctx.session, ctx.workspace_id, sale_id))


@router.post("/{sale_id}/refund")
def refund_sale(
    sale_id: str, payload: RefundIn, ctx: Ctx = Depends(require(Permission.SALE_REFUND))
) -> dict:
    refund = sales.refund_sale(
        ctx.session, workspace_id=ctx.workspace_id, sale_id=sale_id, user_id=ctx.user_id,
        items=[item.model_dump() for item in payload.items],
        reason=payload.reason, restock=payload.restock,
    )
    sale = sales.get_sale(ctx.session, ctx.workspace_id, sale_id)
    return {
        "refund_id": refund.id,
        "amount": str(refund.amount),
        "sale": SaleOut.model_validate(sale),
    }


@router.post("/{sale_id}/cancel")
def cancel_sale(sale_id: str, payload: CancelIn, ctx: Ctx = Depends(require(Permission.SALE_REFUND))) -> dict:
    sale = sales.cancel_sale(
        ctx.session, workspace_id=ctx.workspace_id, sale_id=sale_id,
        user_id=ctx.user_id, reason=payload.reason,
    )
    return {"sale": SaleOut.model_validate(sale)}


@router.get("/{sale_id}/invoice")
def get_invoice(sale_id: str, ctx: Ctx = Depends(require(Permission.SALE_READ))) -> dict:
    sale = sales.get_sale(ctx.session, ctx.workspace_id, sale_id)
    invoice = sales.get_invoice(ctx.session, ctx.workspace_id, sale_id)
    return {
        "id": invoice.id,
        "invoice_number": invoice.invoice_number,
        "total": str(invoice.total),
        "issued_at": invoice.issued_at,
        "sale": SaleOut.model_validate(sale),
        "business": {
            "name": ctx.workspace.name,
            "currency": ctx.workspace.currency,
            "logo_url": ctx.workspace.logo_url,
        },
        "online_payment_enabled": False,
    }


@router.get("/{sale_id}/invoice.pdf")
def invoice_pdf(sale_id: str, ctx: Ctx = Depends(require(Permission.SALE_READ))) -> Response:
    sale = sales.get_sale(ctx.session, ctx.workspace_id, sale_id)
    invoice = sales.get_invoice(ctx.session, ctx.workspace_id, sale_id)
    customer = None
    if sale.customer_id:
        from app.models.crm import Customer

        customer = ctx.session.get(Customer, sale.customer_id)
    pdf = invoices.render_pdf(
        workspace=ctx.workspace, sale=sale, invoice=invoice, customer=customer
    )
    audit.record(
        ctx.session, workspace_id=ctx.workspace_id, user_id=ctx.user_id,
        action="export", entity_type="invoice", entity_id=invoice.id, note="pdf",
    )
    filename = f"{invoice.invoice_number}.pdf"
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )
