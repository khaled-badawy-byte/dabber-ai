"""Domain enums shared by models, services and schemas."""
from __future__ import annotations

from app.core.compat import StrEnum


class MemberStatus(StrEnum):
    ACTIVE = "active"
    INVITED = "invited"
    SUSPENDED = "suspended"


class ProductStatus(StrEnum):
    ACTIVE = "active"
    ARCHIVED = "archived"


class StockMovementType(StrEnum):
    INITIAL = "initial"
    PURCHASE = "purchase"
    SALE = "sale"
    SALE_CANCEL = "sale_cancel"
    RETURN = "return"
    ADJUSTMENT = "adjustment"
    IMPORT = "import"


class SaleStatus(StrEnum):
    COMPLETED = "completed"
    PENDING = "pending"
    CANCELLED = "cancelled"
    PARTIALLY_REFUNDED = "partially_refunded"
    REFUNDED = "refunded"


class PaymentMethod(StrEnum):
    CASH = "cash"
    BANK_TRANSFER = "bank_transfer"
    E_WALLET = "e_wallet"
    MIXED = "mixed"
    OTHER = "other"


class OrderStatus(StrEnum):
    NEW = "new"
    PREPARING = "preparing"
    READY_TO_SHIP = "ready_to_ship"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"
    RETURNED = "returned"


ORDER_STATUS_FLOW: dict[OrderStatus, tuple[OrderStatus, ...]] = {
    OrderStatus.NEW: (OrderStatus.PREPARING, OrderStatus.CANCELLED),
    OrderStatus.PREPARING: (OrderStatus.READY_TO_SHIP, OrderStatus.CANCELLED),
    OrderStatus.READY_TO_SHIP: (OrderStatus.SHIPPED, OrderStatus.CANCELLED),
    OrderStatus.SHIPPED: (OrderStatus.DELIVERED, OrderStatus.RETURNED),
    OrderStatus.DELIVERED: (OrderStatus.RETURNED,),
    OrderStatus.CANCELLED: (),
    OrderStatus.RETURNED: (),
}

ORDER_STATUS_AR = {
    OrderStatus.NEW: "جديد",
    OrderStatus.PREPARING: "قيد التجهيز",
    OrderStatus.READY_TO_SHIP: "جاهز للشحن",
    OrderStatus.SHIPPED: "تم الشحن",
    OrderStatus.DELIVERED: "تم التسليم",
    OrderStatus.CANCELLED: "ملغي",
    OrderStatus.RETURNED: "مرتجع",
}

SALE_STATUS_AR = {
    SaleStatus.COMPLETED: "مكتملة",
    SaleStatus.PENDING: "معلقة",
    SaleStatus.CANCELLED: "ملغاة",
    SaleStatus.PARTIALLY_REFUNDED: "مستردة جزئيًا",
    SaleStatus.REFUNDED: "مستردة بالكامل",
}

PAYMENT_METHOD_AR = {
    PaymentMethod.CASH: "نقدي",
    PaymentMethod.BANK_TRANSFER: "تحويل بنكي",
    PaymentMethod.E_WALLET: "محفظة إلكترونية",
    PaymentMethod.MIXED: "دفع مختلط",
    PaymentMethod.OTHER: "أخرى",
}


class SubscriptionStatus(StrEnum):
    ACTIVE = "active"
    EXPIRED = "expired"
    CANCELLED = "cancelled"
    PENDING = "pending"


class NotificationType(StrEnum):
    LOW_STOCK = "low_stock"
    OUT_OF_STOCK = "out_of_stock"
    NEW_ORDER = "new_order"
    ORDER_DELAYED = "order_delayed"
    SALE = "sale"
    CUSTOMER_FOLLOWUP = "customer_followup"
    PERIODIC_REPORT = "periodic_report"
    SUBSCRIPTION_EXPIRING = "subscription_expiring"


class PaymentDirection(StrEnum):
    IN = "in"
    OUT = "out"


class PaymentReference(StrEnum):
    SALE = "sale"
    ORDER = "order"
    EXPENSE = "expense"
    PURCHASE = "purchase"


class AIPendingStatus(StrEnum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    EXPIRED = "expired"
    FAILED = "failed"


class ImportStatus(StrEnum):
    PREVIEW = "preview"
    IMPORTED = "imported"
    FAILED = "failed"


class AuditAction(StrEnum):
    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"
    LOGIN = "login"
    EXPORT = "export"
    CONFIRM = "confirm"
