"""Auth: registration, login, Telegram initData, refresh, logout."""
from __future__ import annotations

import time

from app.core.errors import AuthError
from app.core.telegram_auth import build_init_data, verify_init_data

from tests.conftest import unique_email


def test_register_creates_user_and_workspace(client):
    email = unique_email()
    response = client.post(
        "/api/v1/auth/register",
        json={"full_name": "منى", "password": "password123", "email": email, "workspace_name": "محل منى"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["user"]["email"] == email
    assert body["workspace"]["name"] == "محل منى"
    assert body["role"] == "owner"
    assert "product.write" in body["permissions"]
    assert body["tokens"]["access_token"]


def test_register_rejects_duplicate_email(client):
    email = unique_email()
    payload = {"full_name": "أحمد", "password": "password123", "email": email}
    assert client.post("/api/v1/auth/register", json=payload).status_code == 201
    assert client.post("/api/v1/auth/register", json=payload).status_code == 409


def test_register_rejects_short_password(client):
    response = client.post(
        "/api/v1/auth/register",
        json={"full_name": "أحمد", "password": "123", "email": unique_email()},
    )
    assert response.status_code == 422


def test_login_and_me(client, account):
    response = client.post(
        "/api/v1/auth/login",
        json={"identifier": account["email"], "password": account["password"]},
    )
    assert response.status_code == 200
    token = response.json()["tokens"]["access_token"]
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["user"]["email"] == account["email"]
    assert len(me.json()["memberships"]) == 1


def test_login_wrong_password(client, account):
    response = client.post(
        "/api/v1/auth/login",
        json={"identifier": account["email"], "password": "wrong-password"},
    )
    assert response.status_code == 401


def test_protected_route_requires_token(client):
    assert client.get("/api/v1/products").status_code == 401


def test_telegram_init_data_valid(client, telegram_init):
    init_data = telegram_init()
    response = client.post("/api/v1/auth/telegram", json={"init_data": init_data})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["user"]["telegram_id"] == 777000111
    assert body["workspace"] is not None


def test_telegram_init_data_rejects_tampering(client, telegram_init):
    response = client.post("/api/v1/auth/telegram", json={"init_data": telegram_init(tamper=True)})
    assert response.status_code == 401


def test_telegram_init_data_rejects_stale_auth_date(client, telegram_init):
    response = client.post("/api/v1/auth/telegram", json={"init_data": telegram_init(age_seconds=7200)})
    assert response.status_code == 401


def test_telegram_init_data_rejects_wrong_token():
    token = "999:WRONG-TOKEN"
    user = {"id": 5, "first_name": "x"}
    init_data = build_init_data(token, user, auth_date=int(time.time()))
    try:
        verify_init_data(init_data, "123456789:TEST-TOKEN-abcdefghijklmnopqrstuvwxyz", 3600)
    except AuthError:
        return
    raise AssertionError("tampered initData should not verify")


def test_refresh_token_rotates_session(client, account):
    refresh = account["data"]["tokens"]["refresh_token"]
    response = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert response.status_code == 200
    assert response.json()["access_token"]


def test_logout_invalidates_old_tokens(client, account):
    old_headers = account["headers"]
    assert client.post("/api/v1/auth/logout", headers=old_headers).status_code == 200
    assert client.get("/api/v1/auth/me", headers=old_headers).status_code == 401
