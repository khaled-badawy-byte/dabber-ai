"""Sales, invoices, refunds and cancellations.

Every write here runs inside the request's single DB transaction: the sale row,
its items, the stock movements, the product balances, the payment and the
invoice either all land or none do.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.core.permissions import Permission, has_permission
from app.core.utils import money, qty, utcnow
from app.models.catalog import Product
from app.models.crm import Customer
from app.models.enums import (
    NotificationType,
    PaymentDirection,
    PaymentMethod,
    PaymentReference,
    SaleStatus,
    StockMovementType,
)
from app.models.sales import Invoice, Payment, Sale, SaleItem, SaleRefund, SaleRefundItem
from app.models.user import Workspace
from app.services import audit, inventory, notifications, subscriptions


@dataclass
class SaleResult:
    sale: Sale
    invoice: Invoice
    replayed: bool = False


def serialize_sale(sale: Sale, invoice: Invoice | None = None) -> dict:
    return {
        "id": sale.id,
        "sale_number": sale.sale_number,
        "status": sale.status,
        "customer_id": sale.customer_id,
        "subtotal": str(money(sale.subtotal)),
        "discount_amount": str(money(sale.discount_amount)),
        "shipping_amount": str(money(sale.shipping_amount)),
        "total": str(money(sale.total)),
        "paid_amount": str(money(sale.paid_amount)),
        "refunded_amount": str(money(sale.refunded_amount)),
        "due_amount": str(money(sale.due_amount)),
        "payment_method": sale.payment_method,
        "sale_date": sale.sale_date.isoformat(),
        "items": [
            {
                "id": item.id,
                "product_id": item.product_id,
                "product_name": item.product_name,
                "quantity": str(item.quantity),
                "unit_price": str(money(item.unit_price)),
                "line_total": str(money(item.line_total)),
            }
            for item in sale.items
        ],
        "invoice": (
            {"id": invoice.id, "invoice_number": invoice.invoice_number, "total": str(money(invoice.total))}
            if invoice
            else None
        ),
    }


def _next_number(session: Session, workspace_id: str, model, field, prefix: str) -> str:
    column = getattr(model, field)
    last = session.execute(
        select(func.max(column)).where(model.workspace_id == workspace_id)
    ).scalar()
    n = 1
    if last:
        tail = str(last).rsplit("-", 1)[-1]
        if tail.isdigit():
            n = int(tail) + 1
    return f"{prefix}-{n:05d}"


def _locked_product(session: Session, workspace_id: str, product_id: str) -> Product:
    stmt = select(Product).where(
        Product.workspace_id == workspace_id,
        Product.id == product_id,
        Product.deleted_at.is_(None),
    )
    try:
        stmt = stmt.with_for_update()
    except Exception:  # pragma: no cover - SQLite
        pass
    product = session.execute(stmt).scalar_one_or_none()
    if product is None:
        raise NotFoundError(f"المنتج {product_id} غير موجود في المساحة دي")
    return product


def create_sale(
    session: Session,
    *,
    workspace: Workspace,
    user_id: str | None,
    role: str | None,
    items: list[dict],
    discount_amount=0,
    shipping_amount=0,
    payment_method: str = PaymentMethod.CASH.value,
    customer_id: str | None = None,
    status: str = SaleStatus.COMPLETED.value,
    paid_amount=None,
    sale_date=None,
    notes: str | None = None,
) -> SaleResult:
    workspace_id = workspace.id
    subscriptions.ensure_active(session, workspace_id)
    subscriptions.check_limit(session, workspace_id, "sales_per_month")

    if not items:
        raise ValidationError("البيعة لازم يكون فيها منتج واحد على الأقل")
    status = SaleStatus(status).value
    if status not in {SaleStatus.COMPLETED.value, SaleStatus.PENDING.value}:
        raise ValidationError("حالة البيع لازم تكون مكتملة أو معلقة عند الإنشاء")
    try:
        PaymentMethod(payment_method)
    except ValueError as exc:
        raise ValidationError("طريقة الدفع غير معروفة") from exc

    if customer_id:
        if not session.execute(
            select(Customer).where(
                Customer.workspace_id == workspace_id,
                Customer.id == customer_id,
                Customer.deleted_at.is_(None),
            )
        ).scalar_one_or_none():
            raise NotFoundError("العميل غير موجود")

    allow_negative = bool(workspace.setting("allow_negative_stock", False)) and has_permission(
        role or "viewer", Permission.INVENTORY_ADJUST
    )

    sale = Sale(
        workspace_id=workspace_id,
        sale_number=_next_number(session, workspace_id, Sale, "sale_number", "S"),
        customer_id=customer_id,
        status=status,
        payment_method=PaymentMethod(payment_method).value,
        sale_date=sale_date or utcnow(),
        notes=notes,
        created_by=user_id,
    )
    session.add(sale)
    session.flush()

    subtotal = Decimal("0.00")
    cogs = Decimal("0.00")
    for raw in items:
        product_id = raw.get("product_id")
        if not product_id:
            raise ValidationError("كل بند لازم يكون له product_id")
        quantity = qty(raw.get("quantity") or 0)
        if quantity <= 0:
            raise ValidationError("الكمية لازم تكون أكبر من صفر")
        product = _locked_product(session, workspace_id, product_id)

        unit_price = money(raw["unit_price"]) if raw.get("unit_price") is not None else money(product.sale_price)
        if unit_price < 0:
            raise ValidationError("سعر البيع ماينفعش يكون سالب")
        line_discount = money(raw.get("line_discount") or 0)
        line_total = money(unit_price * quantity - line_discount)
        if line_total < 0:
            raise ValidationError("خصم البند أكبر من قيمته")

        inventory.apply_stock_change(
            session,
            workspace_id,
            product=product,
            delta=-quantity,
            movement_type=StockMovementType.SALE.value,
            reason=f"بيع {sale.sale_number}",
            user_id=user_id,
            reference_type="sale",
            reference_id=sale.id,
            allow_negative=allow_negative,
        )
        session.add(
            SaleItem(
                sale_id=sale.id,
                product_id=product.id,
                product_name=product.name,
                quantity=quantity,
                unit_price=unit_price,
                unit_cost=money(product.cost_price),
                line_discount=line_discount,
                line_total=line_total,
            )
        )
        subtotal += line_total
        cogs += money(product.cost_price * quantity)

    subtotal = money(subtotal)
    discount = money(discount_amount or 0)
    shipping = money(shipping_amount or 0)
    if discount < 0 or shipping < 0:
        raise ValidationError("الخصم أو الشحن ماينفعش يكون سالب")
    if discount > subtotal:
        raise ValidationError("الخصم أكبر من إجمالي البنود")
    total = money(subtotal - discount + shipping)

    if paid_amount is None:
        paid = total if status == SaleStatus.COMPLETED.value else Decimal("0.00")
    else:
        paid = money(paid_amount)
    if paid < 0 or paid > total:
        raise ValidationError("المدفوع لازم يكون بين صفر والإجمالي")

    sale.subtotal = subtotal
    sale.discount_amount = discount
    sale.shipping_amount = shipping
    sale.total = total
    sale.paid_amount = paid
    sale.cogs = cogs
    session.flush()

    if paid > 0:
        session.add(
            Payment(
                workspace_id=workspace_id,
                reference_type=PaymentReference.SALE.value,
                reference_id=sale.id,
                direction=PaymentDirection.IN.value,
                method=sale.payment_method,
                amount=paid,
                note=f"دفعة على {sale.sale_number}",
                created_by=user_id,
            )
        )

    invoice = Invoice(
        workspace_id=workspace_id,
        sale_id=sale.id,
        invoice_number=_next_number(
            session, workspace_id, Invoice, "invoice_number",
            str(workspace.setting("invoice_prefix", "INV")),
        ),
        total=total,
        snapshot={
            "sale_number": sale.sale_number,
            "customer_id": customer_id,
            "subtotal": str(subtotal),
            "discount": str(discount),
            "shipping": str(shipping),
            "total": str(total),
            "payment_method": sale.payment_method,
        },
    )
    session.add(invoice)
    session.flush()

    subscriptions.increment_usage(session, workspace_id, "sales_per_month")
    audit.record(
        session, workspace_id=workspace_id, user_id=user_id, action="create",
        entity_type="sale", entity_id=sale.id,
        after={"total": total, "cogs": cogs, "items": len(items)},
    )
    notifications.create(
        session,
        workspace_id=workspace_id,
        type=NotificationType.SALE.value,
        title=f"بيعة جديدة {sale.sale_number}",
        body=f"الإجمالي {total} {workspace.currency}",
        data={"reference_id": sale.id, "sale_id": sale.id},
    )
    session.refresh(sale)
    return SaleResult(sale=sale, invoice=invoice)


def list_sales(
    session: Session,
    workspace_id: str,
    *,
    status: str | None = None,
    customer_id: str | None = None,
    date_from=None,
    date_to=None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[Sale], int]:
    conditions = []
    if status:
        conditions.append(Sale.status == status)
    if customer_id:
        conditions.append(Sale.customer_id == customer_id)
    if date_from:
        conditions.append(Sale.sale_date >= date_from)
    if date_to:
        conditions.append(Sale.sale_date <= date_to)
    stmt = select(Sale).where(Sale.workspace_id == workspace_id)
    for cond in conditions:
        stmt = stmt.where(cond)
    total = session.execute(
        select(func.count()).select_from(Sale).where(Sale.workspace_id == workspace_id)
        .where(*conditions)
    ).scalar_one()
    rows = session.execute(
        stmt.order_by(Sale.sale_date.desc()).limit(limit).offset(offset)
    ).scalars().all()
    return list(rows), int(total)


def get_sale(session: Session, workspace_id: str, sale_id: str) -> Sale:
    sale = session.execute(
        select(Sale).where(Sale.workspace_id == workspace_id, Sale.id == sale_id)
    ).scalar_one_or_none()
    if sale is None:
        raise NotFoundError("البيعة غير موجودة")
    return sale


def refund_sale(
    session: Session,
    *,
    workspace_id: str,
    sale_id: str,
    user_id: str | None,
    items: list[dict],
    reason: str | None = None,
    restock: bool = True,
) -> SaleRefund:
    subscriptions.ensure_active(session, workspace_id)
    sale = get_sale(session, workspace_id, sale_id)
    if sale.status in {SaleStatus.CANCELLED.value, SaleStatus.REFUNDED.value}:
        raise ConflictError("البيعة دي ملغاة أو مستردة بالكامل")
    if not items:
        raise ValidationError("حدد البنود المطلوب استردادها")

    refund = SaleRefund(
        workspace_id=workspace_id, sale_id=sale.id, amount=Decimal("0.00"),
        reason=reason, restock=restock, created_by=user_id,
    )
    session.add(refund)
    session.flush()

    items_by_id = {item.id: item for item in sale.items}
    refunded_so_far = _refunded_quantities(session, sale.id)
    amount_total = Decimal("0.00")

    for raw in items:
        sale_item = items_by_id.get(raw.get("sale_item_id"))
        if sale_item is None:
            raise NotFoundError("بند البيع غير موجود في الفاتورة دي")
        quantity = qty(raw.get("quantity") or 0)
        if quantity <= 0:
            raise ValidationError("كمية الاسترداد لازم تكون أكبر من صفر")
        available = sale_item.quantity - refunded_so_far.get(sale_item.id, Decimal("0"))
        if quantity > available:
            raise ValidationError(
                f"الكمية المتاحة للاسترداد من {sale_item.product_name} هي {available}"
            )
        unit_value = money(sale_item.line_total / sale_item.quantity)
        amount = money(unit_value * quantity)
        amount_total += amount
        session.add(
            SaleRefundItem(
                refund_id=refund.id, sale_item_id=sale_item.id, product_id=sale_item.product_id,
                quantity=quantity, unit_price=unit_value, amount=amount,
            )
        )
        if restock:
            product = _locked_product(session, workspace_id, sale_item.product_id)
            inventory.apply_stock_change(
                session, workspace_id, product=product, delta=quantity,
                movement_type=StockMovementType.RETURN.value,
                reason=f"مرتجع {sale.sale_number}", user_id=user_id,
                reference_type="sale_refund", reference_id=refund.id,
                unit_cost=money(sale_item.unit_cost),
            )

    amount_total = money(amount_total)
    refund.amount = amount_total
    sale.refunded_amount = money((sale.refunded_amount or Decimal("0")) + amount_total)
    if sale.refunded_amount >= sale.total:
        sale.status = SaleStatus.REFUNDED.value
    else:
        sale.status = SaleStatus.PARTIALLY_REFUNDED.value
    session.add(
        Payment(
            workspace_id=workspace_id,
            reference_type=PaymentReference.SALE.value,
            reference_id=sale.id,
            direction=PaymentDirection.OUT.value,
            method=sale.payment_method,
            amount=amount_total,
            note=f"استرداد على {sale.sale_number}",
            created_by=user_id,
        )
    )
    session.flush()
    audit.record(
        session, workspace_id=workspace_id, user_id=user_id, action="update",
        entity_type="sale_refund", entity_id=refund.id,
        after={"sale_id": sale.id, "amount": amount_total, "restock": restock},
    )
    return refund


def _refunded_quantities(session: Session, sale_id: str) -> dict[str, Decimal]:
    rows = session.execute(
        select(SaleRefundItem.sale_item_id, func.sum(SaleRefundItem.quantity))
        .join(SaleRefund, SaleRefund.id == SaleRefundItem.refund_id)
        .where(SaleRefund.sale_id == sale_id)
        .group_by(SaleRefundItem.sale_item_id)
    ).all()
    return {item_id: qty(total or 0) for item_id, total in rows}


def cancel_sale(
    session: Session, *, workspace_id: str, sale_id: str, user_id: str | None, reason: str | None = None
) -> Sale:
    subscriptions.ensure_active(session, workspace_id)
    sale = get_sale(session, workspace_id, sale_id)
    if sale.status == SaleStatus.CANCELLED.value:
        raise ConflictError("البيعة ملغاة بالفعل")
    if (sale.refunded_amount or Decimal("0")) > 0:
        raise ConflictError("في استرداد على البيعة دي، اعمل استرداد للباقي بدل الإلغاء")

    for item in sale.items:
        product = _locked_product(session, workspace_id, item.product_id)
        inventory.apply_stock_change(
            session, workspace_id, product=product, delta=item.quantity,
            movement_type=StockMovementType.SALE_CANCEL.value,
            reason=reason or f"إلغاء {sale.sale_number}", user_id=user_id,
            reference_type="sale", reference_id=sale.id, unit_cost=money(item.unit_cost),
        )
    if (sale.paid_amount or Decimal("0")) > 0:
        session.add(
            Payment(
                workspace_id=workspace_id,
                reference_type=PaymentReference.SALE.value,
                reference_id=sale.id,
                direction=PaymentDirection.OUT.value,
                method=sale.payment_method,
                amount=money(sale.paid_amount),
                note=f"إلغاء {sale.sale_number}",
                created_by=user_id,
            )
        )
    sale.status = SaleStatus.CANCELLED.value
    sale.cancelled_at = utcnow()
    session.flush()
    audit.record(
        session, workspace_id=workspace_id, user_id=user_id, action="update",
        entity_type="sale", entity_id=sale.id, after={"status": sale.status, "reason": reason},
    )
    return sale


def get_invoice(session: Session, workspace_id: str, sale_id: str) -> Invoice:
    invoice = session.execute(
        select(Invoice).where(Invoice.workspace_id == workspace_id, Invoice.sale_id == sale_id)
        .order_by(Invoice.issued_at.desc()).limit(1)
    ).scalar_one_or_none()
    if invoice is None:
        raise NotFoundError("مفيش فاتورة للبيعة دي")
    return invoice
