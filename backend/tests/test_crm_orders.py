"""CRM and orders: customer numbers, status timeline, stock at shipping."""
from __future__ import annotations


def _product(api, **kw):
    payload = {"name": "تيشيرت", "sale_price": 250, "cost_price": 150, "quantity": 10}
    payload.update(kw)
    return api.post("/api/v1/products", json=payload).json()


def test_customer_creation_and_stats(api):
    product = _product(api)
    customer = api.post(
        "/api/v1/customers", json={"name": "أحمد سالم", "phone": "01000000000"}
    ).json()
    api.post(
        "/api/v1/sales",
        json={
            "items": [{"product_id": product["id"], "quantity": 2}],
            "customer_id": customer["id"],
            "status": "pending",
            "paid_amount": "100.00",
        },
    )
    stats = api.get(f"/api/v1/customers/{customer['id']}/stats").json()
    assert stats["total_purchases"] == "500.00"
    assert stats["due_balance"] == "400.00"
    assert stats["sales_count"] == 1
    assert api.get("/api/v1/customers/top").json()["items"][0]["name"] == "أحمد سالم"


def test_order_status_timeline_and_stock(api):
    product = _product(api, quantity=5)
    order = api.post(
        "/api/v1/orders",
        json={"items": [{"product_id": product["id"], "quantity": 2}], "shipping_fee": "30.00"},
    ).json()
    assert order["status"] == "new"
    assert order["total"] == "530.00"
    assert order["history"][0]["to_status"] == "new"

    assert api.get(f"/api/v1/products/{product['id']}").json()["quantity"] == "5.000"

    for status in ("preparing", "ready_to_ship", "shipped"):
        response = api.post(f"/api/v1/orders/{order['id']}/status", json={"status": status})
        assert response.status_code == 200, response.text
    assert api.get(f"/api/v1/products/{product['id']}").json()["quantity"] == "3.000"

    detail = api.get(f"/api/v1/orders/{order['id']}").json()
    assert [h["to_status"] for h in detail["history"]] == [
        "new", "preparing", "ready_to_ship", "shipped"
    ]

    delivered = api.post(f"/api/v1/orders/{order['id']}/status", json={"status": "delivered"})
    assert delivered.status_code == 200
    returned = api.post(f"/api/v1/orders/{order['id']}/status", json={"status": "returned"})
    assert returned.status_code == 200
    assert api.get(f"/api/v1/products/{product['id']}").json()["quantity"] == "5.000"


def test_invalid_order_transition_is_rejected(api):
    product = _product(api)
    order = api.post(
        "/api/v1/orders", json={"items": [{"product_id": product["id"], "quantity": 1}]}
    ).json()
    response = api.post(f"/api/v1/orders/{order['id']}/status", json={"status": "delivered"})
    assert response.status_code == 422
    assert "مش مسموح" in response.json()["error"]["message"]


def test_order_creation_emits_notification(api):
    product = _product(api)
    api.post("/api/v1/orders", json={"items": [{"product_id": product["id"], "quantity": 1}]})
    notes = api.get("/api/v1/notifications").json()["items"]
    assert any(n["type"] == "new_order" for n in notes)


def test_supplier_stats(api):
    supplier = api.post("/api/v1/suppliers", json={"name": "مورد القطن", "phone": "01111111111"}).json()
    product = _product(api, supplier_id=supplier["id"], quantity=0)
    api.post(
        "/api/v1/inventory/purchase",
        json={"product_id": product["id"], "quantity": 5, "unit_cost": "100",
              "supplier_id": supplier["id"], "create_expense": True},
    )
    stats = api.get(f"/api/v1/suppliers/{supplier['id']}/stats").json()
    assert stats["products_count"] == 1
    assert stats["purchases_total"] == "500.00"
