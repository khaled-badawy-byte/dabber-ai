"""Central RBAC: roles, permissions and the role -> permission matrix.

Every mutating API route declares the permission it needs; the check happens
server-side in a FastAPI dependency. Hiding buttons in the UI is never the
control.
"""
from __future__ import annotations

from app.core.compat import StrEnum


class Role(StrEnum):
    OWNER = "owner"
    ADMIN = "admin"
    MANAGER = "manager"
    EMPLOYEE = "employee"
    VIEWER = "viewer"


class Permission(StrEnum):
    # catalog & stock
    PRODUCT_READ = "product.read"
    PRODUCT_WRITE = "product.write"
    INVENTORY_READ = "inventory.read"
    INVENTORY_ADJUST = "inventory.adjust"
    # sales & money
    SALE_READ = "sale.read"
    SALE_WRITE = "sale.write"
    SALE_REFUND = "sale.refund"
    EXPENSE_READ = "expense.read"
    EXPENSE_WRITE = "expense.write"
    # CRM & orders
    CUSTOMER_READ = "customer.read"
    CUSTOMER_WRITE = "customer.write"
    SUPPLIER_READ = "supplier.read"
    SUPPLIER_WRITE = "supplier.write"
    ORDER_READ = "order.read"
    ORDER_WRITE = "order.write"
    # insight & AI
    REPORT_READ = "report.read"
    AI_USE = "ai.use"
    AI_MARKETING = "ai.marketing"
    # workspace administration
    TEAM_READ = "team.read"
    TEAM_MANAGE = "team.manage"
    SETTINGS_MANAGE = "settings.manage"
    SUBSCRIPTION_MANAGE = "subscription.manage"


READ_ONLY = {
    Permission.PRODUCT_READ,
    Permission.INVENTORY_READ,
    Permission.SALE_READ,
    Permission.EXPENSE_READ,
    Permission.CUSTOMER_READ,
    Permission.SUPPLIER_READ,
    Permission.ORDER_READ,
    Permission.REPORT_READ,
    Permission.TEAM_READ,
}

EMPLOYEE_PERMISSIONS = READ_ONLY | {
    Permission.SALE_WRITE,
    Permission.EXPENSE_WRITE,
    Permission.CUSTOMER_WRITE,
    Permission.ORDER_WRITE,
    Permission.INVENTORY_ADJUST,
    Permission.AI_USE,
}

MANAGER_PERMISSIONS = EMPLOYEE_PERMISSIONS | {
    Permission.PRODUCT_WRITE,
    Permission.SUPPLIER_WRITE,
    Permission.SALE_REFUND,
    Permission.AI_MARKETING,
}

ADMIN_PERMISSIONS = MANAGER_PERMISSIONS | {
    Permission.TEAM_MANAGE,
    Permission.SETTINGS_MANAGE,
    Permission.SUBSCRIPTION_MANAGE,
}

ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.OWNER: frozenset(Permission),
    Role.ADMIN: frozenset(ADMIN_PERMISSIONS),
    Role.MANAGER: frozenset(MANAGER_PERMISSIONS),
    Role.EMPLOYEE: frozenset(EMPLOYEE_PERMISSIONS),
    Role.VIEWER: frozenset(READ_ONLY),
}


def permissions_for(role: Role | str) -> frozenset[Permission]:
    try:
        return ROLE_PERMISSIONS[Role(str(role))]
    except (ValueError, KeyError):
        return frozenset()


def has_permission(role: Role | str, permission: Permission | str) -> bool:
    return Permission(str(permission)) in permissions_for(role)


def can_manage_members(role: Role | str) -> bool:
    return has_permission(role, Permission.TEAM_MANAGE)


ROLE_LABELS_AR = {
    Role.OWNER: "مالك",
    Role.ADMIN: "مدير النظام",
    Role.MANAGER: "مدير",
    Role.EMPLOYEE: "موظف",
    Role.VIEWER: "مطالع فقط",
}
