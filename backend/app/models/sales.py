"""Sales, line items, refunds, payments and invoices."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, IdMixin, TenantMixin, TimestampMixin
from app.models.enums import PaymentMethod, SaleStatus
from app.core.utils import utcnow


class Sale(Base, IdMixin, TenantMixin, TimestampMixin):
    __tablename__ = "sales"
    __table_args__ = (Index("ix_sale_ws_date", "workspace_id", "sale_date"),)

    sale_number: Mapped[str] = mapped_column(String(32), nullable=False)
    customer_id: Mapped[str | None] = mapped_column(String(32), ForeignKey("customers.id"), index=True)
    status: Mapped[str] = mapped_column(String(24), default=SaleStatus.COMPLETED, nullable=False)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    shipping_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    total: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    paid_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    refunded_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    cogs: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    payment_method: Mapped[str] = mapped_column(String(24), default=PaymentMethod.CASH, nullable=False)
    sale_date: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str | None] = mapped_column(String(32))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime)

    items: Mapped[list["SaleItem"]] = relationship(
        back_populates="sale", cascade="all, delete-orphan", lazy="selectin"
    )

    @property
    def due_amount(self) -> Decimal:
        return (self.total or Decimal("0")) - (self.paid_amount or Decimal("0"))


class SaleItem(Base, IdMixin, TimestampMixin):
    __tablename__ = "sale_items"

    sale_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("sales.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[str] = mapped_column(String(32), ForeignKey("products.id"), nullable=False)
    product_name: Mapped[str] = mapped_column(String(200), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 3), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    line_discount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    line_total: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)

    sale: Mapped["Sale"] = relationship(back_populates="items")


class SaleRefund(Base, IdMixin, TenantMixin, TimestampMixin):
    __tablename__ = "sale_refunds"

    sale_id: Mapped[str] = mapped_column(String(32), ForeignKey("sales.id"), nullable=False, index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(255))
    restock: Mapped[bool] = mapped_column(default=True, nullable=False)
    created_by: Mapped[str | None] = mapped_column(String(32))


class SaleRefundItem(Base, IdMixin, TimestampMixin):
    __tablename__ = "sale_refund_items"

    refund_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("sale_refunds.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sale_item_id: Mapped[str] = mapped_column(String(32), ForeignKey("sale_items.id"), nullable=False)
    product_id: Mapped[str] = mapped_column(String(32), ForeignKey("products.id"), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 3), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)


class Payment(Base, IdMixin, TenantMixin, TimestampMixin):
    __tablename__ = "payments"
    __table_args__ = (Index("ix_payment_ws_ref", "workspace_id", "reference_type", "reference_id"),)

    reference_type: Mapped[str] = mapped_column(String(24), nullable=False)
    reference_id: Mapped[str] = mapped_column(String(32), nullable=False)
    direction: Mapped[str] = mapped_column(String(8), default="in", nullable=False)
    method: Mapped[str] = mapped_column(String(24), default=PaymentMethod.CASH, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    note: Mapped[str | None] = mapped_column(String(255))
    paid_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    created_by: Mapped[str | None] = mapped_column(String(32))


class Invoice(Base, IdMixin, TenantMixin, TimestampMixin):
    __tablename__ = "invoices"

    sale_id: Mapped[str] = mapped_column(String(32), ForeignKey("sales.id"), nullable=False, index=True)
    invoice_number: Mapped[str] = mapped_column(String(32), nullable=False)
    total: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="issued", nullable=False)
    issued_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    snapshot: Mapped[dict] = mapped_column(__import__("sqlalchemy").JSON, default=dict, nullable=False)
