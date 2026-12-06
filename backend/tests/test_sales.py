"""Sales: money math, stock movement, idempotency, refunds, invoices."""
from __future__ import annotations

from decimal import Decimal

from sqlalchemy import func, select

from app.database import session_scope
from app.models.sales import Sale


def _product(api, **kw):
    payload = {"name": "تيشيرت", "sale_price": "250.00", "cost_price": "150.00", "quantity": "10"}
    payload.update(kw)
    return api.post("/api/v1/products", json=payload).json()


def test_sale_decrements_stock_and_computes_totals(api):
    product = _product(api)
    response = api.post(
        "/api/v1/sales",
        json={
            "items": [{"product_id": product["id"], "quantity": 3}],
            "discount_amount": "50.00",
            "shipping_amount": "25.00",
        },
    )
    assert response.status_code == 201, response.text
    sale = response.json()
    assert sale["subtotal"] == "750.00"
    assert sale["total"] == "725.00"
    assert sale["paid_amount"] == "725.00"
    assert sale["invoice"]["invoice_number"].startswith("INV-")
    assert api.get(f"/api/v1/products/{product['id']}").json()["quantity"] == "7.000"


def test_sale_rejects_more_than_available(api):
    product = _product(api, quantity="1")
    response = api.post(
        "/api/v1/sales", json={"items": [{"product_id": product["id"], "quantity": 5}]}
    )
    assert response.status_code == 422
    assert api.get(f"/api/v1/products/{product['id']}").json()["quantity"] == "1.000"


def test_sale_allows_negative_stock_only_with_setting(api):
    product = _product(api, quantity="1")
    api.patch("/api/v1/workspaces/current", json={"settings": {"allow_negative_stock": True}})
    response = api.post(
        "/api/v1/sales", json={"items": [{"product_id": product["id"], "quantity": 3}]}
    )
    assert response.status_code == 201, response.text
    assert api.get(f"/api/v1/products/{product['id']}").json()["quantity"] == "-2.000"


def test_idempotency_key_prevents_double_posting(api):
    product = _product(api, quantity="10")
    payload = {
        "items": [{"product_id": product["id"], "quantity": 2}],
        "idempotency_key": "sale-key-001",
    }
    first = api.post("/api/v1/sales", json=payload)
    second = api.post("/api/v1/sales", json=payload)
    assert first.status_code == 201
    assert second.status_code in (201, 200)
    assert first.json()["id"] == second.json()["id"]
    assert api.get(f"/api/v1/products/{product['id']}").json()["quantity"] == "8.000"
    with session_scope() as session:
        assert session.execute(select(func.count()).select_from(Sale)).scalar_one() == 1


def test_partial_refund_restores_stock_and_status(api):
    product = _product(api, quantity="5")
    sale = api.post(
        "/api/v1/sales", json={"items": [{"product_id": product["id"], "quantity": 4}]}
    ).json()
    item_id = sale["items"][0]["id"]
    refund = api.post(
        f"/api/v1/sales/{sale['id']}/refund",
        json={"items": [{"sale_item_id": item_id, "quantity": 1}], "reason": "مقاس غلط"},
    )
    assert refund.status_code == 200, refund.text
    assert refund.json()["amount"] == "250.00"
    assert refund.json()["sale"]["status"] == "partially_refunded"
    assert api.get(f"/api/v1/products/{product['id']}").json()["quantity"] == "2.000"


def test_full_refund_marks_sale_refunded(api):
    product = _product(api, quantity="2")
    sale = api.post(
        "/api/v1/sales", json={"items": [{"product_id": product["id"], "quantity": 2}]}
    ).json()
    refund = api.post(
        f"/api/v1/sales/{sale['id']}/refund",
        json={"items": [{"sale_item_id": sale["items"][0]["id"], "quantity": 2}]},
    )
    assert refund.status_code == 200
    assert refund.json()["sale"]["status"] == "refunded"
    assert api.get(f"/api/v1/products/{product['id']}").json()["quantity"] == "2.000"


def test_cancel_sale_restores_stock(api):
    product = _product(api, quantity="3")
    sale = api.post(
        "/api/v1/sales", json={"items": [{"product_id": product["id"], "quantity": 3}]}
    ).json()
    cancelled = api.post(f"/api/v1/sales/{sale['id']}/cancel", json={"reason": "طلب ملغي"})
    assert cancelled.status_code == 200
    assert cancelled.json()["sale"]["status"] == "cancelled"
    assert api.get(f"/api/v1/products/{product['id']}").json()["quantity"] == "3.000"


def test_invoice_pdf_is_generated(api):
    product = _product(api)
    sale = api.post(
        "/api/v1/sales", json={"items": [{"product_id": product["id"], "quantity": 1}]}
    ).json()
    response = api.get(f"/api/v1/sales/{sale['id']}/invoice.pdf")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content[:4] == b"%PDF"
    assert len(response.content) > 2000


def test_pending_sale_keeps_due_amount(api):
    product = _product(api)
    sale = api.post(
        "/api/v1/sales",
        json={
            "items": [{"product_id": product["id"], "quantity": 2}],
            "status": "pending",
            "paid_amount": "100.00",
        },
    ).json()
    assert sale["status"] == "pending"
    assert sale["paid_amount"] == "100.00"
    detail = api.get(f"/api/v1/sales/{sale['id']}").json()
    assert Decimal(detail["total"]) - Decimal(detail["paid_amount"]) == Decimal("400.00")


def test_discount_larger_than_subtotal_is_rejected(api):
    product = _product(api)
    response = api.post(
        "/api/v1/sales",
        json={"items": [{"product_id": product["id"], "quantity": 1}], "discount_amount": "9999"},
    )
    assert response.status_code == 422
