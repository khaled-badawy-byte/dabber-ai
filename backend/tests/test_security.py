"""Security controls: headers, uploads, injection, token audiences."""
from __future__ import annotations


def test_security_headers_present(client):
    response = client.get("/api/v1/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "SAMEORIGIN"


def test_health_endpoint_reports_capabilities(client):
    body = client.get("/api/v1/health").json()
    assert body["status"] == "ok"
    assert body["database"]["ok"] is True
    assert body["payments"]["online_enabled"] is False


def test_fake_image_upload_is_rejected(api):
    product = api.post("/api/v1/products", json={"name": "أ", "sale_price": 10}).json()
    response = api.post(
        f"/api/v1/products/{product['id']}/image",
        files={"file": ("evil.png", b"<script>alert(1)</script>", "image/png")},
    )
    assert response.status_code == 422


def test_real_png_signature_is_accepted(api):
    product = api.post("/api/v1/products", json={"name": "ب", "sale_price": 10}).json()
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
    response = api.post(
        f"/api/v1/products/{product['id']}/image",
        files={"file": ("ok.png", png, "image/png")},
    )
    assert response.status_code == 200, response.text
    assert response.json()["image_url"].startswith("/uploads/products/")


def test_sql_injection_in_search_is_harmless(api):
    api.post("/api/v1/products", json={"name": "تيشيرت", "sale_price": 10})
    response = api.get("/api/v1/products?q=%27%20OR%201%3D1%3B%20DROP%20TABLE%20products%3B--")
    assert response.status_code == 200
    assert response.json()["items"] == []
    assert api.get("/api/v1/products").json()["total"] == 1


def test_user_payload_never_contains_password_hash(account):
    dumped = str(account["data"])
    assert "argon2" not in dumped
    assert "password_hash" not in dumped


def test_app_token_cannot_access_admin(client, account):
    assert client.get("/api/v1/admin/overview", headers=account["headers"]).status_code == 401


def test_unknown_route_returns_json_error(client):
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "http_error"
