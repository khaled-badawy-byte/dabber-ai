"""Expense categories and expenses."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Index, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.utils import utcnow
from app.database.base import Base, IdMixin, SoftDeleteMixin, TenantMixin, TimestampMixin


class ExpenseCategory(Base, IdMixin, TenantMixin, TimestampMixin):
    __tablename__ = "expense_categories"
    __table_args__ = (UniqueConstraint("workspace_id", "name", name="uq_expcat_ws_name"),)

    name: Mapped[str] = mapped_column(String(80), nullable=False)
    is_system: Mapped[bool] = mapped_column(default=False, nullable=False)


class Expense(Base, IdMixin, TenantMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "expenses"
    __table_args__ = (Index("ix_expense_ws_date", "workspace_id", "expense_date"),)

    category_id: Mapped[str | None] = mapped_column(
        String(32), ForeignKey("expense_categories.id"), index=True
    )
    supplier_id: Mapped[str | None] = mapped_column(String(32), ForeignKey("suppliers.id"))
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    description: Mapped[str] = mapped_column(String(255), default="")
    expense_date: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    payment_method: Mapped[str] = mapped_column(String(24), default="cash", nullable=False)
    receipt_url: Mapped[str | None] = mapped_column(String(255))
    notes: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str | None] = mapped_column(String(32))
