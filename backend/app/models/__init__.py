"""Import every model so SQLAlchemy registers all mappers."""
from app.models.ai import AIConversation, AIMessage, AIPendingAction, AIUsageCounter
from app.models.catalog import Category, Product, StockMovement, Supplier
from app.models.crm import Customer
from app.models.enums import (
    ORDER_STATUS_FLOW,
    ORDER_STATUS_AR,
    PAYMENT_METHOD_AR,
    SALE_STATUS_AR,
    AIPendingStatus,
    AuditAction,
    ImportStatus,
    MemberStatus,
    NotificationType,
    OrderStatus,
    PaymentDirection,
    PaymentMethod,
    PaymentReference,
    ProductStatus,
    SaleStatus,
    StockMovementType,
    SubscriptionStatus,
)
from app.models.finance import Expense, ExpenseCategory
from app.models.orders import Order, OrderItem, OrderStatusHistory
from app.models.sales import Invoice, Payment, Sale, SaleItem, SaleRefund, SaleRefundItem
from app.models.subscription import (
    PlatformSetting,
    Subscription,
    SubscriptionPlan,
    UsageRecord,
)
from app.models.system import (
    AuditLog,
    ErrorLog,
    IdempotencyKey,
    ImportJob,
    Notification,
    NotificationPreference,
)
from app.models.user import PermissionCatalog, RoleDefinition, User, Workspace, WorkspaceMember

__all__ = [
    "AIConversation", "AIMessage", "AIPendingAction", "AIUsageCounter",
    "Category", "Product", "StockMovement", "Supplier",
    "Customer", "Expense", "ExpenseCategory",
    "Order", "OrderItem", "OrderStatusHistory",
    "Invoice", "Payment", "Sale", "SaleItem", "SaleRefund", "SaleRefundItem",
    "PlatformSetting", "Subscription", "SubscriptionPlan", "UsageRecord",
    "AuditLog", "ErrorLog", "IdempotencyKey", "ImportJob", "Notification",
    "NotificationPreference",
    "PermissionCatalog", "RoleDefinition", "User", "Workspace", "WorkspaceMember",
    "MemberStatus", "ProductStatus", "StockMovementType", "SaleStatus", "PaymentMethod",
    "OrderStatus", "ORDER_STATUS_FLOW", "ORDER_STATUS_AR", "SALE_STATUS_AR",
    "PAYMENT_METHOD_AR", "SubscriptionStatus", "NotificationType", "PaymentDirection",
    "PaymentReference", "AIPendingStatus", "ImportStatus", "AuditAction",
]
