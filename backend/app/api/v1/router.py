"""Aggregates every API router under /api/v1."""
from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import (
    admin,
    ai,
    auth,
    customers,
    expenses,
    health,
    imports,
    notifications,
    orders,
    products,
    reports,
    sales,
    subscription,
    team,
    workspaces,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(workspaces.router)
api_router.include_router(products.router)
api_router.include_router(sales.router)
api_router.include_router(expenses.router)
api_router.include_router(customers.router)
api_router.include_router(orders.router)
api_router.include_router(reports.router)
api_router.include_router(notifications.router)
api_router.include_router(subscription.router)
api_router.include_router(team.router)
api_router.include_router(ai.router)
api_router.include_router(imports.router)
api_router.include_router(admin.router)
