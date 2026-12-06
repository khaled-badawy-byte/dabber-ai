"""Bot wiring, Arabic number parsing and notification push bookkeeping."""
from __future__ import annotations

from app.core.utils import parse_amount


def test_dispatcher_registers_handlers():
    from app.bot.main import build_dispatcher

    dispatcher = build_dispatcher()
    assert len(dispatcher.sub_routers) == 5
    total = sum(
        len(r.message.handlers) + len(r.callback_query.handlers)
        for r in dispatcher.sub_routers
    )
    assert total >= 25


def test_parse_amount_handles_arabic_digits_and_separators():
    assert parse_amount("٢٥٠") == 250
    assert parse_amount("1,250.50") == 1250.50
    assert parse_amount("350 ج.م") == 350


def test_pending_notifications_are_marked_sent(client, account, api):
    from app.bot.notifier import collect_pending
    from app.database import session as db
    from app.models.user import User

    with db.session_scope() as s:
        user = s.get(User, account["user"]["id"])
        user.telegram_id = 555000111

    created = api.post(
        "/api/v1/products",
        json={"name": "منتج منخفض", "sale_price": 10, "quantity": 10, "min_quantity": 5},
    ).json()
    adjust = api.post(
        "/api/v1/inventory/adjust",
        json={"product_id": created["id"], "delta": -7, "movement_type": "damage",
              "reason": "تالف"},
    )
    assert adjust.status_code == 200, adjust.text
    pending = collect_pending()
    assert any("مخزون منخفض" in text for _, text in pending)
    assert collect_pending() == []  # nothing pushed twice
