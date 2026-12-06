"""Plans, limits, expiry and the deliberately disabled checkout."""
from __future__ import annotations


def test_free_plan_product_limit_is_enforced(client, account, api, admin_headers):
    plan = next(
        p for p in client.get("/api/v1/admin/plans", headers=admin_headers).json()["items"]
        if p["code"] == "free"
    )
    limits = dict(plan["limits"])
    limits["products"] = 2
    client.patch(
        f"/api/v1/admin/plans/{plan['id']}", headers=admin_headers,
        json={**plan, "limits": limits},
    )
    assert api.post("/api/v1/products", json={"name": "أ", "sale_price": 10}).status_code == 201
    assert api.post("/api/v1/products", json={"name": "ب", "sale_price": 10}).status_code == 201
    third = api.post("/api/v1/products", json={"name": "ج", "sale_price": 10})
    assert third.status_code == 402
    assert third.json()["error"]["code"] == "plan_limit_reached"


def test_expired_subscription_blocks_writes_but_not_reads(client, account, api, admin_headers):
    client.post(
        f"/api/v1/admin/subscriptions/{account['workspace']['id']}/activate",
        headers=admin_headers, json={"plan_code": "free", "days": -1},
    )
    product = api.post("/api/v1/products", json={"name": "أ", "sale_price": 10})
    assert product.status_code == 402
    assert product.json()["error"]["details"]["reason"] == "subscription_expired"
    assert api.get("/api/v1/products").status_code == 200
    assert api.get("/api/v1/reports/dashboard").status_code == 200


def test_upgrading_after_activation_restores_writes(client, account, api, admin_headers):
    client.post(
        f"/api/v1/admin/subscriptions/{account['workspace']['id']}/activate",
        headers=admin_headers, json={"plan_code": "free", "days": -1},
    )
    assert api.post("/api/v1/products", json={"name": "أ", "sale_price": 10}).status_code == 402
    client.post(
        f"/api/v1/admin/subscriptions/{account['workspace']['id']}/activate",
        headers=admin_headers, json={"plan_code": "pro", "days": 30},
    )
    assert api.post("/api/v1/products", json={"name": "أ", "sale_price": 10}).status_code == 201


def test_subscription_endpoint_reports_usage(api):
    api.post("/api/v1/products", json={"name": "أ", "sale_price": 10})
    body = api.get("/api/v1/subscription").json()
    assert body["plan"]["code"] == "free"
    assert body["is_active"] is True
    assert body["usage"]["products"]["used"] == 1
    assert body["usage"]["products"]["limit"] == 50


def test_online_upgrade_refuses_because_no_provider_is_wired(api):
    response = api.post("/api/v1/subscription/upgrade")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "payment_not_configured"
