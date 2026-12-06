"""Inventory: products, stock ledger, negative-stock rules, soft delete."""
from __future__ import annotations

from sqlalchemy import select

from app.database import session_scope
from app.models.catalog import StockMovement


def test_create_and_update_product(api):
    created = api.post(
        "/api/v1/products",
        json={"name": "تيشيرت قطن", "sale_price": "250.00", "cost_price": "150.00", "quantity": "10"},
    )
    assert created.status_code == 201, created.text
    product = created.json()
    assert product["sku"]
    assert product["quantity"] == "10.000"

    updated = api.patch(f"/api/v1/products/{product['id']}", json={"sale_price": "275.50"})
    assert updated.status_code == 200
    assert updated.json()["sale_price"] == "275.50"


def test_stock_adjustment_writes_ledger(api):
    product = api.post(
        "/api/v1/products", json={"name": "كاب", "sale_price": 120, "quantity": 5}
    ).json()
    adjusted = api.post(
        "/api/v1/inventory/adjust",
        json={"product_id": product["id"], "delta": 7, "reason": "جرد", "type": "adjustment"},
    )
    assert adjusted.status_code == 200, adjusted.text
    assert adjusted.json()["quantity_after"] == "12.000"

    movements = api.get(f"/api/v1/products/{product['id']}/movements").json()["items"]
    assert len(movements) == 2
    assert movements[0]["type"] == "adjustment"


def test_negative_stock_is_blocked(api):
    product = api.post(
        "/api/v1/products", json={"name": "حزام", "sale_price": 100, "quantity": 2}
    ).json()
    response = api.post(
        "/api/v1/inventory/adjust",
        json={"product_id": product["id"], "delta": -5, "reason": "خطأ"},
    )
    assert response.status_code == 422
    assert "الكمية" in response.json()["error"]["message"]
    assert api.get(f"/api/v1/products/{product['id']}").json()["quantity"] == "2.000"


def test_low_stock_notification_is_created(api):
    product = api.post(
        "/api/v1/products",
        json={"name": "شاحن", "sale_price": 300, "quantity": 3, "min_quantity": 2},
    ).json()
    api.post(
        "/api/v1/inventory/adjust",
        json={"product_id": product["id"], "delta": -2, "reason": "تالف"},
    )
    notes = api.get("/api/v1/notifications").json()["items"]
    assert any(n["type"] == "low_stock" for n in notes)


def test_deleting_product_keeps_movement_history(api):
    product = api.post(
        "/api/v1/products", json={"name": "جاكيت", "sale_price": 700, "quantity": 4}
    ).json()
    assert api.delete(f"/api/v1/products/{product['id']}").status_code == 200
    assert api.get(f"/api/v1/products/{product['id']}").status_code == 404

    with session_scope() as session:
        rows = session.execute(
            select(StockMovement).where(StockMovement.product_id == product["id"])
        ).scalars().all()
        assert len(rows) == 1
        assert rows[0].quantity_delta == 4


def test_purchase_increases_stock_and_can_book_expense(api):
    product = api.post(
        "/api/v1/products", json={"name": "بنطلون", "sale_price": 400, "cost_price": 200, "quantity": 0}
    ).json()
    response = api.post(
        "/api/v1/inventory/purchase",
        json={"product_id": product["id"], "quantity": 10, "unit_cost": "210.00", "create_expense": True},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["movement"]["quantity_after"] == "10.000"
    assert body["expense_amount"] == "2100.00"
    assert len(api.get("/api/v1/expenses").json()["items"]) == 1


def test_inventory_summary_numbers(api):
    api.post("/api/v1/products", json={"name": "أ", "sale_price": 100, "cost_price": 60, "quantity": 5})
    api.post("/api/v1/products", json={"name": "ب", "sale_price": 200, "cost_price": 150, "quantity": 2, "min_quantity": 5})
    summary = api.get("/api/v1/inventory/summary").json()
    assert summary["total_products"] == 2
    assert summary["low_stock_count"] == 1
    assert summary["stock_value_cost"] == "600.00"
    assert summary["stock_value_sale"] == "900.00"
