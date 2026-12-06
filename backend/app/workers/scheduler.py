"""Periodic housekeeping: subscription expiry, follow-ups, delayed orders, reports."""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

from sqlalchemy import select

from app.core.utils import utcnow
from app.database.session import session_scope
from app.models.enums import NotificationType, OrderStatus, SubscriptionStatus
from app.models.orders import Order
from app.models.subscription import Subscription
from app.models.user import Workspace
from app.services import crm, notifications, subscriptions

log = logging.getLogger("dabber.worker")
DEFAULT_INTERVAL_MINUTES = 15


def run_once() -> dict:
    """One pass of every recurring check. Safe to call repeatedly."""
    stats = {"expired_subscriptions": 0, "followups": 0, "delayed_orders": 0, "expiring": 0}
    with session_scope() as session:
        stats["expired_subscriptions"] = subscriptions.expire_due_subscriptions(session)

        expiring = session.execute(
            select(Subscription).where(
                Subscription.status == SubscriptionStatus.ACTIVE.value,
                Subscription.expires_at.is_not(None),
                Subscription.expires_at <= utcnow() + timedelta(days=3),
            )
        ).scalars().all()
        for sub in expiring:
            notifications.create(
                session, workspace_id=sub.workspace_id,
                type=NotificationType.SUBSCRIPTION_EXPIRING.value,
                title="الاشتراك قرب ينتهي",
                body=f"الاشتراك هينتهي في {sub.expires_at:%Y-%m-%d}",
                data={"reference_id": sub.id, "subscription_id": sub.id},
                dedupe_hours=48,
            )
            stats["expiring"] += 1

        for workspace in session.execute(select(Workspace).where(Workspace.is_active.is_(True))).scalars():
            for customer in crm.due_followups(session, workspace.id):
                if notifications.create(
                    session, workspace_id=workspace.id,
                    type=NotificationType.CUSTOMER_FOLLOWUP.value,
                    title=f"متابعة العميل: {customer.name}",
                    body=customer.phone or "",
                    data={"reference_id": f"followup-{customer.id}-{utcnow().date()}",
                          "customer_id": customer.id},
                ):
                    stats["followups"] += 1

            delayed = session.execute(
                select(Order).where(
                    Order.workspace_id == workspace.id,
                    Order.expected_delivery_at.is_not(None),
                    Order.expected_delivery_at < utcnow(),
                    Order.status.in_([OrderStatus.NEW.value, OrderStatus.PREPARING.value,
                                      OrderStatus.READY_TO_SHIP.value, OrderStatus.SHIPPED.value]),
                )
            ).scalars().all()
            for order in delayed:
                if notifications.create(
                    session, workspace_id=workspace.id,
                    type=NotificationType.ORDER_DELAYED.value,
                    title=f"طلب متأخر: {order.order_number}",
                    body="الموعد المتوقع للتسليم عدّى",
                    data={"reference_id": order.id, "order_id": order.id},
                    dedupe_hours=48,
                ):
                    stats["delayed_orders"] += 1
    return stats


async def loop(interval_minutes: int = DEFAULT_INTERVAL_MINUTES) -> None:
    while True:
        try:
            stats = await asyncio.to_thread(run_once)
            log.info("worker pass: %s", stats)
        except Exception:  # keep the loop alive
            log.exception("worker pass failed")
        await asyncio.sleep(max(interval_minutes, 1) * 60)


if __name__ == "__main__":  # python -m app.workers.scheduler --once
    import sys

    if "--once" in sys.argv:
        print(run_once())
    else:
        asyncio.run(loop())
