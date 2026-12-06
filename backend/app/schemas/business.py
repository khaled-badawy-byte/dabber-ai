"""Business-domain schemas: catalog, sales, finance, CRM, orders."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.schemas.common import Money, ORMModel, Qty


# --- catalog -----------------------------------------------------------
class CategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = None


class CategoryOut(ORMModel):
    id: str
    name: str
    description: str | None


class ProductIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    sale_price: Decimal = Field(ge=0)
    cost_price: Decimal = Field(default=Decimal("0"), ge=0)
    quantity: Decimal = Field(default=Decimal("0"), ge=0)
    min_quantity: Decimal = Field(default=Decimal("0"), ge=0)
    sku: str | None = Field(default=None, max_length=64)
    barcode: str | None = Field(default=None, max_length=64)
    category_id: str | None = None
    supplier_id: str | None = None
    description: str | None = None
    image_url: str | None = None


class ProductUpdateIn(BaseModel):
    name: str | None = Field(default=None, max_length=200)
    sale_price: Decimal | None = Field(default=None, ge=0)
    cost_price: Decimal | None = Field(default=None, ge=0)
    min_quantity: Decimal | None = Field(default=None, ge=0)
    barcode: str | None = None
    category_id: str | None = None
    supplier_id: str | None = None
    description: str | None = None
    image_url: str | None = None
    status: str | None = None


class ProductOut(ORMModel):
    id: str
    name: str
    description: str | None
    sku: str
    barcode: str | None
    category_id: str | None
    supplier_id: str | None
    cost_price: Money
    sale_price: Money
    quantity: Qty
    min_quantity: Qty
    image_url: str | None
    status: str
    created_at: datetime


class StockAdjustIn(BaseModel):
    product_id: str
    delta: Decimal
    reason: str | None = Field(default=None, max_length=255)
    type: str = "adjustment"


class PurchaseIn(BaseModel):
    product_id: str
    quantity: Decimal = Field(gt=0)
    unit_cost: Decimal | None = Field(default=None, ge=0)
    supplier_id: str | None = None
    create_expense: bool = False


class MovementOut(ORMModel):
    id: str
    product_id: str
    type: str
    quantity_delta: Qty
    quantity_after: Qty
    reason: str | None
    reference_type: str | None
    reference_id: str | None
    created_at: datetime


# --- sales -------------------------------------------------------------
class SaleItemIn(BaseModel):
    product_id: str
    quantity: Decimal = Field(gt=0)
    unit_price: Decimal | None = Field(default=None, ge=0)
    line_discount: Decimal = Field(default=Decimal("0"), ge=0)


class SaleCreateIn(BaseModel):
    items: list[SaleItemIn] = Field(min_length=1)
    discount_amount: Decimal = Field(default=Decimal("0"), ge=0)
    shipping_amount: Decimal = Field(default=Decimal("0"), ge=0)
    payment_method: str = "cash"
    customer_id: str | None = None
    status: str = "completed"
    paid_amount: Decimal | None = Field(default=None, ge=0)
    sale_date: datetime | None = None
    notes: str | None = None
    idempotency_key: str | None = Field(default=None, max_length=120)


class SaleItemOut(ORMModel):
    id: str
    product_id: str
    product_name: str
    quantity: Qty
    unit_price: Money
    line_total: Money


class SaleOut(ORMModel):
    id: str
    sale_number: str
    customer_id: str | None
    status: str
    subtotal: Money
    discount_amount: Money
    shipping_amount: Money
    total: Money
    paid_amount: Money
    refunded_amount: Money
    payment_method: str
    sale_date: datetime
    notes: str | None
    items: list[SaleItemOut] = []


class RefundItemIn(BaseModel):
    sale_item_id: str
    quantity: Decimal = Field(gt=0)


class RefundIn(BaseModel):
    items: list[RefundItemIn] = Field(min_length=1)
    reason: str | None = None
    restock: bool = True


class CancelIn(BaseModel):
    reason: str | None = None


# --- finance -----------------------------------------------------------
class ExpenseIn(BaseModel):
    amount: Decimal = Field(gt=0)
    description: str = Field(default="", max_length=255)
    category_id: str | None = None
    supplier_id: str | None = None
    expense_date: datetime | None = None
    payment_method: str = "cash"
    notes: str | None = None
    receipt_url: str | None = None


class ExpenseUpdateIn(BaseModel):
    amount: Decimal | None = Field(default=None, gt=0)
    description: str | None = None
    category_id: str | None = None
    supplier_id: str | None = None
    expense_date: datetime | None = None
    payment_method: str | None = None
    notes: str | None = None


class ExpenseOut(ORMModel):
    id: str
    amount: Money
    description: str
    category_id: str | None
    supplier_id: str | None
    expense_date: datetime
    payment_method: str
    notes: str | None


class ExpenseCategoryOut(ORMModel):
    id: str
    name: str
    is_system: bool


# --- CRM ---------------------------------------------------------------
class CustomerIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    phone: str | None = Field(default=None, max_length=32)
    email: str | None = Field(default=None, max_length=255)
    address: str | None = Field(default=None, max_length=255)
    notes: str | None = None
    tags: str | None = None
    follow_up_at: str | None = None


class CustomerUpdateIn(BaseModel):
    name: str | None = None
    phone: str | None = None
    email: str | None = None
    address: str | None = None
    notes: str | None = None
    tags: str | None = None
    follow_up_at: str | None = None


class CustomerOut(ORMModel):
    id: str
    name: str
    phone: str | None
    email: str | None
    address: str | None
    notes: str | None
    tags: str | None
    follow_up_at: str | None
    created_at: datetime


class SupplierIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: str | None = None
    email: str | None = None
    address: str | None = None
    notes: str | None = None
    opening_balance: Decimal = Field(default=Decimal("0"), ge=0)


class SupplierOut(ORMModel):
    id: str
    name: str
    phone: str | None
    email: str | None
    address: str | None
    notes: str | None
    opening_balance: Money


# --- orders ------------------------------------------------------------
class OrderItemIn(BaseModel):
    product_id: str
    quantity: Decimal = Field(gt=0)
    unit_price: Decimal | None = Field(default=None, ge=0)


class OrderCreateIn(BaseModel):
    items: list[OrderItemIn] = Field(min_length=1)
    customer_id: str | None = None
    discount_amount: Decimal = Field(default=Decimal("0"), ge=0)
    shipping_fee: Decimal = Field(default=Decimal("0"), ge=0)
    delivery_address: str | None = None
    shipping_company: str | None = None
    tracking_number: str | None = None
    expected_delivery_at: datetime | None = None
    notes: str | None = None


class OrderItemOut(ORMModel):
    id: str
    product_id: str
    product_name: str
    quantity: Qty
    unit_price: Money
    line_total: Money


class OrderHistoryOut(ORMModel):
    id: str
    from_status: str | None
    to_status: str
    changed_by: str | None
    note: str | None
    created_at: datetime


class OrderOut(ORMModel):
    id: str
    order_number: str
    customer_id: str | None
    status: str
    subtotal: Money
    discount_amount: Money
    shipping_fee: Money
    total: Money
    delivery_address: str | None
    shipping_company: str | None
    tracking_number: str | None
    ordered_at: datetime
    expected_delivery_at: datetime | None
    notes: str | None
    items: list[OrderItemOut] = []
    history: list[OrderHistoryOut] = []


class OrderUpdateIn(BaseModel):
    delivery_address: str | None = None
    shipping_company: str | None = None
    tracking_number: str | None = None
    notes: str | None = None
    expected_delivery_at: datetime | None = None


class OrderStatusIn(BaseModel):
    status: str
    note: str | None = None
