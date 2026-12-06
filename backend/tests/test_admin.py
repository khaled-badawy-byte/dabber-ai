"""Admin dashboard: separate auth, platform metrics, AI settings."""
from __future__ import annotations


def test_admin_endpoints_reject_normal_user_token(account, client):
    response = client.get("/api/v1/admin/overview", headers=account["headers"])
    assert response.status_code == 401


def test_admin_login_and_overview(client, account, admin_headers):
    overview = client.get("/api/v1/admin/overview", headers=admin_headers)
    assert overview.status_code == 200
    body = overview.json()
    assert body["users"] >= 1
    assert body["workspaces"] >= 1
    assert body["subscriptions_active"] >= 1
    assert body["ai_enabled"] is False


def test_admin_can_suspend_and_reactivate_user(client, account, admin_headers):
    user_id = account["user"]["id"]
    suspended = client.patch(
        f"/api/v1/admin/users/{user_id}?is_active=false", headers=admin_headers
    )
    assert suspended.status_code == 200
    assert client.get("/api/v1/auth/me", headers=account["headers"]).status_code == 401
    client.patch(f"/api/v1/admin/users/{user_id}?is_active=true", headers=admin_headers)


def test_admin_broadcast_creates_notifications(client, account, api, admin_headers):
    response = client.post(
        "/api/v1/admin/notifications", headers=admin_headers,
        json={"title": "تحديث المنصة", "body": "نسخة جديدة"},
    )
    assert response.status_code == 200
    assert response.json()["sent"] >= 1
    notes = api.get("/api/v1/notifications").json()["items"]
    assert any(n["title"] == "تحديث المنصة" for n in notes)


def test_admin_ai_config_is_stored_masked_and_activates_ai(client, admin_headers, api):
    before = client.get("/api/v1/admin/ai-config", headers=admin_headers).json()
    assert before["enabled"] is False
    assert before["api_key_set"] is False

    updated = client.put(
        "/api/v1/admin/ai-config", headers=admin_headers,
        json={"provider": "gemini", "base_url": "https://example.invalid", "model": "gemini-test",
              "api_key": "secret-key-value", "temperature": 0.3, "max_tokens": 512},
    )
    assert updated.status_code == 200
    body = updated.json()
    assert body["enabled"] is True
    assert body["api_key_set"] is True
    assert "secret-key-value" not in updated.text
    assert api.get("/api/v1/ai/status").json()["enabled"] is True


def test_admin_audit_log_records_actions(client, api, admin_headers):
    api.post("/api/v1/products", json={"name": "أ", "sale_price": 10})
    log = client.get("/api/v1/admin/audit", headers=admin_headers).json()["items"]
    assert any(entry["entity_type"] == "product" for entry in log)
