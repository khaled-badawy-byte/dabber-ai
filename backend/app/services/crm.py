"""Customers, suppliers and their lifetime numbers."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, ValidationError
from app.core.utils import money, utcnow
from app.models.catalog import Supplier
from app.models.crm import Customer
from app.models.enums import SaleStatus
from app.models.orders import Order
from app.models.sales import Sale
from app.repositories.base import CustomerRepository, SupplierRepository
from app.services import audit, subscriptions

# Pending sales are real sales with money still owed (see finance.py).
COUNTED_SALES = (
    SaleStatus.COMPLETED.value,
    SaleStatus.PARTIALLY_REFUNDED.value,
    SaleStatus.PENDING.value,
)


def list_customers(
    session: Session, workspace_id: str, *, q: str | None = None, limit: int = 50, offset: int = 0
) -> tuple[list[Customer], int]:
    repo = CustomerRepository(session, workspace_id)
    conditions = []
    if q:
        like = f"%{q.strip()}%"
        conditions.append(
            or_(Customer.name.ilike(like), Customer.phone.ilike(like), Customer.email.ilike(like))
        )
    return (
        list(repo.list(*conditions, order_by=Customer.name, limit=limit, offset=offset)),
        repo.count(*conditions),
    )


def create_customer(
    session: Session, workspace_id: str, *, user_id: str | None, name: str,
    phone: str | None = None, email: str | None = None, address: str | None = None,
    notes: str | None = None, tags: str | None = None, follow_up_at: str | None = None,
) -> Customer:
    subscriptions.ensure_active(session, workspace_id)
    if not (name or "").strip():
        raise ValidationError("اسم العميل مطلوب")
    subscriptions.check_limit(session, workspace_id, "customers")
    customer = CustomerRepository(session, workspace_id).create(
        name=name.strip(), phone=phone, email=email, address=address,
        notes=notes, tags=tags, follow_up_at=follow_up_at,
    )
    audit.record(
        session, workspace_id=workspace_id, user_id=user_id, action="create",
        entity_type="customer", entity_id=customer.id, after={"name": customer.name},
    )
    return customer


def get_customer(session: Session, workspace_id: str, customer_id: str) -> Customer:
    return CustomerRepository(session, workspace_id).get(customer_id)


def update_customer(
    session: Session, workspace_id: str, customer_id: str, *, user_id: str | None, **values
) -> Customer:
    subscriptions.ensure_active(session, workspace_id)
    repo = CustomerRepository(session, workspace_id)
    customer = repo.get(customer_id)
    allowed = {"name", "phone", "email", "address", "notes", "tags", "follow_up_at"}
    updates = {k: v for k, v in values.items() if k in allowed and v is not None}
    if updates:
        repo.update(customer, **updates)
        audit.record(
            session, workspace_id=workspace_id, user_id=user_id, action="update",
            entity_type="customer", entity_id=customer.id, after=updates,
        )
    return customer


def delete_customer(session: Session, workspace_id: str, customer_id: str, *, user_id: str | None) -> None:
    subscriptions.ensure_active(session, workspace_id)
    repo = CustomerRepository(session, workspace_id)
    customer = repo.get(customer_id)
    repo.soft_delete(customer)
    audit.record(
        session, workspace_id=workspace_id, user_id=user_id, action="delete",
        entity_type="customer", entity_id=customer.id, before={"name": customer.name},
    )


def customer_stats(session: Session, workspace_id: str, customer_id: str) -> dict:
    customer = get_customer(session, workspace_id, customer_id)
    sales = session.execute(
        select(Sale).where(
            Sale.workspace_id == workspace_id,
            Sale.customer_id == customer_id,
            Sale.status.in_(COUNTED_SALES),
        ).order_by(Sale.sale_date.desc())
    ).scalars().all()
    total_purchases = money(sum((s.total or Decimal("0")) for s in sales))
    due = money(sum(((s.total or Decimal("0")) - (s.paid_amount or Decimal("0"))) for s in sales))
    orders_count = int(
        session.execute(
            select(func.count()).select_from(Order).where(
                Order.workspace_id == workspace_id, Order.customer_id == customer_id
            )
        ).scalar_one()
    )
    return {
        "customer": customer,
        "total_purchases": total_purchases,
        "orders_count": orders_count,
        "sales_count": len(sales),
        "due_balance": due,
        "last_purchase_at": sales[0].sale_date if sales else None,
        "recent_sales": sales[:5],
    }


def top_customers(session: Session, workspace_id: str, limit: int = 5) -> list[dict]:
    rows = session.execute(
        select(
            Customer.id, Customer.name,
            func.coalesce(func.sum(Sale.total), 0).label("total"),
            func.count(Sale.id).label("count"),
        )
        .join(Sale, Sale.customer_id == Customer.id)
        .where(
            Customer.workspace_id == workspace_id,
            Customer.deleted_at.is_(None),
            Sale.status.in_(COUNTED_SALES),
        )
        .group_by(Customer.id, Customer.name)
        .order_by(func.coalesce(func.sum(Sale.total), 0).desc())
        .limit(limit)
    ).all()
    return [
        {"customer_id": cid, "name": name, "total": money(total), "sales_count": int(count)}
        for cid, name, total, count in rows
    ]


def due_followups(session: Session, workspace_id: str) -> list[Customer]:
    today = utcnow().date().isoformat()
    return list(
        session.execute(
            select(Customer).where(
                Customer.workspace_id == workspace_id,
                Customer.deleted_at.is_(None),
                Customer.follow_up_at.is_not(None),
                Customer.follow_up_at <= today,
            )
        ).scalars().all()
    )


# --- suppliers ---------------------------------------------------------
def list_suppliers(
    session: Session, workspace_id: str, *, q: str | None = None, limit: int = 50, offset: int = 0
) -> tuple[list[Supplier], int]:
    repo = SupplierRepository(session, workspace_id)
    conditions = []
    if q:
        like = f"%{q.strip()}%"
        conditions.append(or_(Supplier.name.ilike(like), Supplier.phone.ilike(like)))
    return (
        list(repo.list(*conditions, order_by=Supplier.name, limit=limit, offset=offset)),
        repo.count(*conditions),
    )


def create_supplier(
    session: Session, workspace_id: str, *, user_id: str | None, name: str,
    phone: str | None = None, email: str | None = None, address: str | None = None,
    notes: str | None = None, opening_balance=0,
) -> Supplier:
    subscriptions.ensure_active(session, workspace_id)
    if not (name or "").strip():
        raise ValidationError("اسم المورد مطلوب")
    supplier = SupplierRepository(session, workspace_id).create(
        name=name.strip(), phone=phone, email=email, address=address,
        notes=notes, opening_balance=money(opening_balance or 0),
    )
    audit.record(
        session, workspace_id=workspace_id, user_id=user_id, action="create",
        entity_type="supplier", entity_id=supplier.id, after={"name": supplier.name},
    )
    return supplier


def get_supplier(session: Session, workspace_id: str, supplier_id: str) -> Supplier:
    return SupplierRepository(session, workspace_id).get(supplier_id)


def supplier_stats(session: Session, workspace_id: str, supplier_id: str) -> dict:
    from app.models.finance import Expense

    supplier = get_supplier(session, workspace_id, supplier_id)
    purchases = session.execute(
        select(func.coalesce(func.sum(Expense.amount), 0)).where(
            Expense.workspace_id == workspace_id,
            Expense.supplier_id == supplier_id,
            Expense.deleted_at.is_(None),
        )
    ).scalar_one()
    from app.models.catalog import Product

    products = session.execute(
        select(Product).where(
            Product.workspace_id == workspace_id,
            Product.supplier_id == supplier_id,
            Product.deleted_at.is_(None),
        )
    ).scalars().all()
    return {
        "supplier": supplier,
        "purchases_total": money(purchases or 0),
        "payable_balance": money((supplier.opening_balance or Decimal("0")) + Decimal(str(purchases or 0))),
        "products_count": len(products),
        "products": products[:20],
    }
