"""Products, stock movements and inventory analytics.

Stock changes and their movement rows always happen in the same DB transaction
(the request-level unit of work), so the ledger and the balance cannot drift.
"""
from __future__ import annotations

from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.core.utils import money, qty, utcnow
from app.models.catalog import Category, Product, StockMovement, Supplier
from app.models.enums import NotificationType, ProductStatus, StockMovementType
from app.repositories.base import ProductRepository
from app.services import audit, notifications, subscriptions


def _lock_stmt(stmt):
    """Row lock on engines that support it (PostgreSQL). SQLite serialises writes."""
    try:
        return stmt.with_for_update()
    except Exception:  # pragma: no cover
        return stmt


def list_products(
    session: Session,
    workspace_id: str,
    *,
    q: str | None = None,
    category_id: str | None = None,
    status: str | None = None,
    low_stock: bool = False,
    out_of_stock: bool = False,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[Product], int]:
    repo = ProductRepository(session, workspace_id)
    conditions = []
    if q:
        like = f"%{q.strip()}%"
        conditions.append(
            or_(Product.name.ilike(like), Product.sku.ilike(like), Product.barcode.ilike(like))
        )
    if category_id:
        conditions.append(Product.category_id == category_id)
    if status:
        conditions.append(Product.status == status)
    if low_stock:
        conditions.append(Product.quantity <= Product.min_quantity)
    if out_of_stock:
        conditions.append(Product.quantity <= 0)
    items = list(repo.list(*conditions, order_by=Product.created_at.desc(), limit=limit, offset=offset))
    total = repo.count(*conditions)
    return items, total


def get_product(session: Session, workspace_id: str, product_id: str) -> Product:
    return ProductRepository(session, workspace_id).get(product_id)


def _sku(session: Session, workspace_id: str, name: str) -> str:
    base = "".join(ch for ch in name.upper() if ch.isalnum())[:6] or "PRD"
    n = 1
    while True:
        candidate = f"{base}-{n:04d}"
        exists = session.execute(
            select(Product).where(Product.workspace_id == workspace_id, Product.sku == candidate)
        ).scalar_one_or_none()
        if exists is None:
            return candidate
        n += 1


def create_product(
    session: Session,
    workspace_id: str,
    *,
    user_id: str | None,
    name: str,
    sale_price,
    cost_price=0,
    quantity=0,
    min_quantity=0,
    sku: str | None = None,
    barcode: str | None = None,
    category_id: str | None = None,
    supplier_id: str | None = None,
    description: str | None = None,
    image_url: str | None = None,
) -> Product:
    subscriptions.ensure_active(session, workspace_id)
    subscriptions.check_limit(session, workspace_id, "products")
    if not (name or "").strip():
        raise ValidationError("اسم المنتج مطلوب")
    sale = money(sale_price)
    cost = money(cost_price or 0)
    if sale < 0 or cost < 0:
        raise ValidationError("السعر ماينفعش يكون سالب")
    start_qty = qty(quantity or 0)
    if start_qty < 0:
        raise ValidationError("الكمية ماينفعش تكون سالبة")

    final_sku = (sku or "").strip() or _sku(session, workspace_id, name)
    if session.execute(
        select(Product).where(Product.workspace_id == workspace_id, Product.sku == final_sku)
    ).scalar_one_or_none():
        raise ConflictError("كود المنتج (SKU) مستخدم بالفعل")

    if category_id and not session.execute(
        select(Category).where(Category.workspace_id == workspace_id, Category.id == category_id)
    ).scalar_one_or_none():
        raise NotFoundError("التصنيف غير موجود")

    repo = ProductRepository(session, workspace_id)
    product = repo.create(
        name=name.strip(),
        description=description,
        sku=final_sku,
        barcode=barcode,
        category_id=category_id,
        supplier_id=supplier_id,
        cost_price=cost,
        sale_price=sale,
        quantity=start_qty,
        min_quantity=qty(min_quantity or 0),
        image_url=image_url,
        status=ProductStatus.ACTIVE.value,
    )
    if start_qty > 0:
        session.add(
            StockMovement(
                workspace_id=workspace_id,
                product_id=product.id,
                type=StockMovementType.INITIAL.value,
                quantity_delta=start_qty,
                quantity_after=start_qty,
                unit_cost=cost,
                reason="رصيد افتتاحي",
                created_by=user_id,
            )
        )
        session.flush()
    audit.record(
        session, workspace_id=workspace_id, user_id=user_id, action="create",
        entity_type="product", entity_id=product.id,
        after={"name": product.name, "sale_price": sale, "quantity": start_qty},
    )
    return product


def update_product(
    session: Session, workspace_id: str, product_id: str, *, user_id: str | None, **values
) -> Product:
    subscriptions.ensure_active(session, workspace_id)
    repo = ProductRepository(session, workspace_id)
    product = repo.get(product_id)
    before = {
        "name": product.name,
        "sale_price": product.sale_price,
        "cost_price": product.cost_price,
        "min_quantity": product.min_quantity,
        "status": product.status,
    }
    allowed = {
        "name", "description", "barcode", "category_id", "supplier_id", "cost_price",
        "sale_price", "min_quantity", "image_url", "status",
    }
    updates = {}
    for key, value in values.items():
        if key not in allowed or value is None:
            continue
        if key in {"cost_price", "sale_price"}:
            value = money(value)
            if value < 0:
                raise ValidationError("السعر ماينفعش يكون سالب")
        if key == "min_quantity":
            value = qty(value)
        if key == "status":
            value = ProductStatus(value).value
        updates[key] = value
    if not updates:
        return product
    repo.update(product, **updates)
    audit.record(
        session, workspace_id=workspace_id, user_id=user_id, action="update",
        entity_type="product", entity_id=product.id, before=before,
        after={k: getattr(product, k) for k in updates},
    )
    return product


def archive_product(session: Session, workspace_id: str, product_id: str, *, user_id: str | None) -> Product:
    """Soft delete: the product disappears from lists, its history stays."""
    subscriptions.ensure_active(session, workspace_id)
    repo = ProductRepository(session, workspace_id)
    product = repo.get(product_id)
    repo.update(product, status=ProductStatus.ARCHIVED.value)
    repo.soft_delete(product)
    audit.record(
        session, workspace_id=workspace_id, user_id=user_id, action="delete",
        entity_type="product", entity_id=product.id, before={"name": product.name},
    )
    return product


def apply_stock_change(
    session: Session,
    workspace_id: str,
    *,
    product: Product,
    delta: Decimal,
    movement_type: str,
    reason: str | None = None,
    user_id: str | None = None,
    reference_type: str | None = None,
    reference_id: str | None = None,
    unit_cost: Decimal | None = None,
    allow_negative: bool = False,
) -> StockMovement:
    """Apply a delta and write the ledger row. Caller owns the transaction."""
    delta = qty(delta)
    if delta == 0:
        raise ValidationError("التغيير في الكمية صفر")
    new_qty = qty((product.quantity or Decimal("0")) + delta)
    if new_qty < 0 and not allow_negative:
        raise ValidationError(
            f"الكمية المتاحة من {product.name} هي {product.quantity}. مش ممكن تخصم {abs(delta)}"
        )
    product.quantity = new_qty
    movement = StockMovement(
        workspace_id=workspace_id,
        product_id=product.id,
        type=str(movement_type),
        quantity_delta=delta,
        quantity_after=new_qty,
        unit_cost=unit_cost if unit_cost is not None else product.cost_price,
        reference_type=reference_type,
        reference_id=reference_id,
        reason=reason,
        created_by=user_id,
    )
    session.add(movement)
    session.flush()
    _maybe_notify_stock(session, workspace_id, product)
    return movement


def _maybe_notify_stock(session: Session, workspace_id: str, product: Product) -> None:
    if product.quantity <= 0:
        notifications.create(
            session,
            workspace_id=workspace_id,
            type=NotificationType.OUT_OF_STOCK.value,
            title=f"خلص من المخزن: {product.name}",
            body="الكمية وصلت صفر، محتاج تطلب من المورد",
            data={"reference_id": product.id, "product_id": product.id},
        )
    elif product.quantity <= product.min_quantity:
        notifications.create(
            session,
            workspace_id=workspace_id,
            type=NotificationType.LOW_STOCK.value,
            title=f"مخزون منخفض: {product.name}",
            body=f"باقي {product.quantity} والحد الأدنى {product.min_quantity}",
            data={"reference_id": product.id, "product_id": product.id},
        )


def adjust_stock(
    session: Session,
    workspace_id: str,
    product_id: str,
    *,
    delta,
    movement_type: str,
    reason: str | None,
    user_id: str | None,
) -> StockMovement:
    subscriptions.ensure_active(session, workspace_id)
    product = session.execute(
        _lock_stmt(
            select(Product).where(
                Product.workspace_id == workspace_id,
                Product.id == product_id,
                Product.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if product is None:
        raise NotFoundError("المنتج غير موجود")
    movement = apply_stock_change(
        session, workspace_id, product=product, delta=delta,
        movement_type=movement_type, reason=reason, user_id=user_id,
    )
    audit.record(
        session, workspace_id=workspace_id, user_id=user_id, action="update",
        entity_type="stock_movement", entity_id=movement.id,
        after={"product_id": product_id, "delta": str(delta), "after": str(product.quantity)},
    )
    return movement


def record_purchase(
    session: Session,
    workspace_id: str,
    product_id: str,
    *,
    quantity,
    unit_cost=None,
    user_id: str | None,
    supplier_id: str | None = None,
    create_expense: bool = False,
):
    """Stock in from a supplier; optionally books the spend as an expense."""
    from app.models.finance import Expense, ExpenseCategory

    subscriptions.ensure_active(session, workspace_id)
    product = get_product(session, workspace_id, product_id)
    cost = money(unit_cost) if unit_cost is not None else product.cost_price
    if unit_cost is not None:
        product.cost_price = cost
    movement = apply_stock_change(
        session, workspace_id, product=product, delta=qty(quantity),
        movement_type=StockMovementType.PURCHASE.value, reason="مشتريات من مورد",
        user_id=user_id, unit_cost=cost,
    )
    expense = None
    if create_expense:
        category = session.execute(
            select(ExpenseCategory).where(
                ExpenseCategory.workspace_id == workspace_id, ExpenseCategory.name == "مشتريات"
            )
        ).scalar_one_or_none()
        expense = Expense(
            workspace_id=workspace_id,
            category_id=category.id if category else None,
            supplier_id=supplier_id,
            amount=money(cost * qty(quantity)),
            description=f"شراء {quantity} من {product.name}",
            expense_date=utcnow(),
            created_by=user_id,
        )
        session.add(expense)
        session.flush()
    return movement, expense


def movements(
    session: Session, workspace_id: str, *, product_id: str | None = None, limit: int = 50, offset: int = 0
) -> list[StockMovement]:
    stmt = select(StockMovement).where(StockMovement.workspace_id == workspace_id)
    if product_id:
        stmt = stmt.where(StockMovement.product_id == product_id)
    stmt = stmt.order_by(StockMovement.created_at.desc()).limit(limit).offset(offset)
    return list(session.execute(stmt).scalars().all())


def inventory_summary(session: Session, workspace_id: str) -> dict:
    base = select(Product).where(
        Product.workspace_id == workspace_id,
        Product.deleted_at.is_(None),
        Product.status == ProductStatus.ACTIVE.value,
    )
    products = list(session.execute(base).scalars().all())
    total_products = len(products)
    low = [p for p in products if 0 < p.quantity <= p.min_quantity]
    out = [p for p in products if p.quantity <= 0]
    value_cost = sum((p.cost_price or Decimal("0")) * p.quantity for p in products)
    value_sale = sum((p.sale_price or Decimal("0")) * p.quantity for p in products)

    top = session.execute(
        select(
            StockMovement.product_id,
            func.sum(func.abs(StockMovement.quantity_delta)).label("moved"),
        )
        .join(Product, Product.id == StockMovement.product_id)
        .where(
            StockMovement.workspace_id == workspace_id,
            StockMovement.quantity_delta < 0,
            Product.deleted_at.is_(None),
        )
        .group_by(StockMovement.product_id)
        .order_by(func.sum(func.abs(StockMovement.quantity_delta)).desc())
        .limit(5)
    ).all()
    names = {p.id: p.name for p in products}
    return {
        "total_products": total_products,
        "low_stock_count": len(low),
        "out_of_stock_count": len(out),
        "stock_value_cost": money(value_cost),
        "stock_value_sale": money(value_sale),
        "low_stock": [
            {"id": p.id, "name": p.name, "quantity": p.quantity, "min_quantity": p.min_quantity}
            for p in low[:20]
        ],
        "out_of_stock": [{"id": p.id, "name": p.name} for p in out[:20]],
        "top_moving": [
            {"product_id": pid, "name": names.get(pid, ""), "quantity_moved": moved}
            for pid, moved in top
        ],
    }


def categories(session: Session, workspace_id: str) -> list[Category]:
    return list(
        session.execute(
            select(Category)
            .where(Category.workspace_id == workspace_id, Category.deleted_at.is_(None))
            .order_by(Category.name)
        ).scalars().all()
    )


def create_category(session: Session, workspace_id: str, name: str, description: str | None = None) -> Category:
    name = (name or "").strip()
    if not name:
        raise ValidationError("اسم التصنيف مطلوب")
    if session.execute(
        select(Category).where(Category.workspace_id == workspace_id, Category.name == name)
    ).scalar_one_or_none():
        raise ConflictError("التصنيف موجود بالفعل")
    category = Category(workspace_id=workspace_id, name=name, description=description)
    session.add(category)
    session.flush()
    return category
