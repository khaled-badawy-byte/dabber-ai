"""Orders with a real status timeline and stock effects at shipping/return."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.core.utils import money, qty, utcnow
from app.models.catalog import Product
from app.models.crm import Customer
from app.models.enums import (
    ORDER_STATUS_FLOW,
    NotificationType,
    OrderStatus,
    StockMovementType,
)
from app.models.orders import Order, OrderItem, OrderStatusHistory
from app.services import audit, inventory, notifications, subscriptions


def _next_number(session: Session, workspace_id: str) -> str:
    last = session.execute(
        select(func.max(Order.order_number)).where(Order.workspace_id == workspace_id)
    ).scalar()
    n = 1
    if last:
        tail = str(last).rsplit("-", 1)[-1]
        if tail.isdigit():
            n = int(tail) + 1
    return f"O-{n:05d}"


def create_order(
    session: Session,
    workspace_id: str,
    *,
    user_id: str | None,
    items: list[dict],
    customer_id: str | None = None,
    discount_amount=0,
    shipping_fee=0,
    delivery_address: str | None = None,
    shipping_company: str | None = None,
    tracking_number: str | None = None,
    expected_delivery_at: datetime | None = None,
    notes: str | None = None,
) -> Order:
    subscriptions.ensure_active(session, workspace_id)
    subscriptions.check_limit(session, workspace_id, "orders")
    if not items:
        raise ValidationError("الطلب لازم يكون فيه منتج واحد على الأقل")
    if customer_id and not session.execute(
        select(Customer).where(
            Customer.workspace_id == workspace_id,
            Customer.id == customer_id,
            Customer.deleted_at.is_(None),
        )
    ).scalar_one_or_none():
        raise NotFoundError("العميل غير موجود")

    order = Order(
        workspace_id=workspace_id,
        order_number=_next_number(session, workspace_id),
        customer_id=customer_id,
        status=OrderStatus.NEW.value,
        delivery_address=delivery_address,
        shipping_company=shipping_company,
        tracking_number=tracking_number,
        expected_delivery_at=expected_delivery_at,
        notes=notes,
        created_by=user_id,
        ordered_at=utcnow(),
    )
    session.add(order)
    session.flush()

    subtotal = Decimal("0.00")
    for raw in items:
        product_id = raw.get("product_id")
        product = session.execute(
            select(Product).where(
                Product.workspace_id == workspace_id,
                Product.id == product_id,
                Product.deleted_at.is_(None),
            )
        ).scalar_one_or_none()
        if product is None:
            raise NotFoundError(f"المنتج {product_id} غير موجود")
        quantity = qty(raw.get("quantity") or 0)
        if quantity <= 0:
            raise ValidationError("الكمية لازم تكون أكبر من صفر")
        unit_price = money(raw["unit_price"]) if raw.get("unit_price") is not None else money(product.sale_price)
        line_total = money(unit_price * quantity)
        subtotal += line_total
        session.add(
            OrderItem(
                order_id=order.id, product_id=product.id, product_name=product.name,
                quantity=quantity, unit_price=unit_price, line_total=line_total,
            )
        )

    subtotal = money(subtotal)
    discount = money(discount_amount or 0)
    shipping = money(shipping_fee or 0)
    if discount < 0 or shipping < 0 or discount > subtotal:
        raise ValidationError("قيم الخصم أو الشحن غير صحيحة")
    order.subtotal = subtotal
    order.discount_amount = discount
    order.shipping_fee = shipping
    order.total = money(subtotal - discount + shipping)
    session.add(
        OrderStatusHistory(
            order_id=order.id, from_status=None, to_status=OrderStatus.NEW.value,
            changed_by=user_id, note="إنشاء الطلب",
        )
    )
    session.flush()
    audit.record(
        session, workspace_id=workspace_id, user_id=user_id, action="create",
        entity_type="order", entity_id=order.id, after={"total": order.total},
    )
    notifications.create(
        session, workspace_id=workspace_id, type=NotificationType.NEW_ORDER.value,
        title=f"طلب جديد {order.order_number}",
        body=f"إجمالي الطلب {order.total}",
        data={"reference_id": order.id, "order_id": order.id},
    )
    session.refresh(order)
    return order


def list_orders(
    session: Session, workspace_id: str, *, status: str | None = None,
    customer_id: str | None = None, limit: int = 50, offset: int = 0,
) -> tuple[list[Order], int]:
    conditions = []
    if status:
        conditions.append(Order.status == status)
    if customer_id:
        conditions.append(Order.customer_id == customer_id)
    rows = session.execute(
        select(Order).where(Order.workspace_id == workspace_id).where(*conditions)
        .order_by(Order.ordered_at.desc()).limit(limit).offset(offset)
    ).scalars().all()
    total = session.execute(
        select(func.count()).select_from(Order).where(Order.workspace_id == workspace_id)
        .where(*conditions)
    ).scalar_one()
    return list(rows), int(total)


def get_order(session: Session, workspace_id: str, order_id: str) -> Order:
    order = session.execute(
        select(Order).where(Order.workspace_id == workspace_id, Order.id == order_id)
    ).scalar_one_or_none()
    if order is None:
        raise NotFoundError("الطلب غير موجود")
    return order


def update_status(
    session: Session, workspace_id: str, order_id: str, *, new_status: str,
    user_id: str | None, note: str | None = None,
) -> Order:
    subscriptions.ensure_active(session, workspace_id)
    order = get_order(session, workspace_id, order_id)
    try:
        target = OrderStatus(new_status)
    except ValueError as exc:
        raise ValidationError("حالة الطلب غير معروفة") from exc
    current = OrderStatus(order.status)
    if target == current:
        raise ConflictError("الطلب في الحالة دي بالفعل")
    if target not in ORDER_STATUS_FLOW[current]:
        raise ValidationError(
            f"مش مسموح تنقل الطلب من {current.value} إلى {target.value}"
        )

    if target == OrderStatus.SHIPPED:
        for item in order.items:
            product = session.execute(
                select(Product).where(
                    Product.workspace_id == workspace_id, Product.id == item.product_id
                )
            ).scalar_one()
            inventory.apply_stock_change(
                session, workspace_id, product=product, delta=-item.quantity,
                movement_type=StockMovementType.SALE.value,
                reason=f"شحن طلب {order.order_number}", user_id=user_id,
                reference_type="order", reference_id=order.id,
            )
    elif target in {OrderStatus.RETURNED, OrderStatus.CANCELLED} and current in {
        OrderStatus.SHIPPED, OrderStatus.DELIVERED
    }:
        for item in order.items:
            product = session.execute(
                select(Product).where(
                    Product.workspace_id == workspace_id, Product.id == item.product_id
                )
            ).scalar_one()
            inventory.apply_stock_change(
                session, workspace_id, product=product, delta=item.quantity,
                movement_type=StockMovementType.RETURN.value,
                reason=f"إرجاع طلب {order.order_number}", user_id=user_id,
                reference_type="order", reference_id=order.id,
            )

    previous = order.status
    order.status = target.value
    session.add(
        OrderStatusHistory(
            order_id=order.id, from_status=previous, to_status=target.value,
            changed_by=user_id, note=note,
        )
    )
    session.flush()
    audit.record(
        session, workspace_id=workspace_id, user_id=user_id, action="update",
        entity_type="order", entity_id=order.id,
        before={"status": previous}, after={"status": target.value},
    )
    session.refresh(order)
    return order


def update_order(
    session: Session, workspace_id: str, order_id: str, *, user_id: str | None, **values
) -> Order:
    subscriptions.ensure_active(session, workspace_id)
    order = get_order(session, workspace_id, order_id)
    allowed = {"delivery_address", "shipping_company", "tracking_number", "notes", "expected_delivery_at"}
    updates = {k: v for k, v in values.items() if k in allowed and v is not None}
    for key, value in updates.items():
        setattr(order, key, value)
    session.flush()
    if updates:
        audit.record(
            session, workspace_id=workspace_id, user_id=user_id, action="update",
            entity_type="order", entity_id=order.id, after=updates,
        )
    return order
