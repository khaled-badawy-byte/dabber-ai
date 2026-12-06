"""Tenant-scoped repository primitives.

Every query goes through `_scoped()` which always adds `workspace_id = ctx`,
so a missing filter cannot leak another company's rows.
"""
from __future__ import annotations

from typing import Any, Iterable, Sequence

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.core.utils import utcnow
from app.models.catalog import Product, Supplier
from app.models.crm import Customer
from app.models.finance import Expense
from app.models.orders import Order
from app.models.sales import Sale


class TenantRepository:
    model: type

    def __init__(self, session: Session, workspace_id: str) -> None:
        self.session = session
        self.workspace_id = workspace_id

    # -- query helpers -------------------------------------------------
    def _scoped(self) -> Select:
        return select(self.model).where(self.model.workspace_id == self.workspace_id)

    def _apply_soft_delete(self, stmt: Select, include_deleted: bool) -> Select:
        if hasattr(self.model, "deleted_at") and not include_deleted:
            stmt = stmt.where(self.model.deleted_at.is_(None))
        return stmt

    def get(self, entity_id: str, *, include_deleted: bool = False) -> Any:
        stmt = self._scoped().where(self.model.id == entity_id)
        stmt = self._apply_soft_delete(stmt, include_deleted)
        obj = self.session.execute(stmt).scalar_one_or_none()
        if obj is None:
            raise NotFoundError()
        return obj

    def find(self, entity_id: str, *, include_deleted: bool = False) -> Any | None:
        stmt = self._scoped().where(self.model.id == entity_id)
        stmt = self._apply_soft_delete(stmt, include_deleted)
        return self.session.execute(stmt).scalar_one_or_none()

    def list(
        self,
        *conditions: Iterable,
        order_by=None,
        limit: int = 50,
        offset: int = 0,
        include_deleted: bool = False,
    ) -> Sequence[Any]:
        stmt = self._scoped()
        stmt = self._apply_soft_delete(stmt, include_deleted)
        for cond in conditions:
            stmt = stmt.where(cond)
        if order_by is not None:
            stmt = stmt.order_by(order_by)
        else:
            stmt = stmt.order_by(self.model.created_at.desc())
        stmt = stmt.limit(limit).offset(offset)
        return self.session.execute(stmt).scalars().all()

    def count(self, *conditions: Iterable, include_deleted: bool = False) -> int:
        stmt = select(func.count()).select_from(self.model).where(
            self.model.workspace_id == self.workspace_id
        )
        stmt = self._apply_soft_delete(stmt, include_deleted)
        for cond in conditions:
            stmt = stmt.where(cond)
        return int(self.session.execute(stmt).scalar_one())

    # -- writes --------------------------------------------------------
    def create(self, **values: Any) -> Any:
        obj = self.model(workspace_id=self.workspace_id, **values)
        self.session.add(obj)
        self.session.flush()
        return obj

    def update(self, obj: Any, **values: Any) -> Any:
        for key, value in values.items():
            setattr(obj, key, value)
        self.session.flush()
        return obj

    def soft_delete(self, obj: Any) -> Any:
        if hasattr(obj, "deleted_at"):
            obj.deleted_at = utcnow()
        else:  # pragma: no cover - defensive
            self.session.delete(obj)
        self.session.flush()
        return obj


class ProductRepository(TenantRepository):
    model = Product


class CustomerRepository(TenantRepository):
    model = Customer


class SupplierRepository(TenantRepository):
    model = Supplier


class SaleRepository(TenantRepository):
    model = Sale


class OrderRepository(TenantRepository):
    model = Order


class ExpenseRepository(TenantRepository):
    model = Expense
