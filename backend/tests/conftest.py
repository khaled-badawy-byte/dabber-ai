"""Test fixtures: isolated database per test, seeded plans, ready-made clients."""
from __future__ import annotations

import os
import uuid

os.environ["ENV"] = "test"
os.environ["SECRET_KEY"] = "test-secret-key-for-pytest-only-0123456789"
os.environ["TELEGRAM_BOT_TOKEN"] = "123456789:TEST-TOKEN-abcdefghijklmnopqrstuvwxyz"
os.environ["TELEGRAM_INIT_DATA_MAX_AGE_SECONDS"] = "3600"
os.environ["ADMIN_EMAIL"] = "admin@dabber.test"
os.environ["ADMIN_PASSWORD"] = "admin-test-password"
os.environ["AI_PROVIDER"] = "none"
os.environ["RATE_LIMIT_PER_MINUTE"] = "100000"
os.environ["LOGIN_RATE_LIMIT"] = "100000"
os.environ["DATABASE_URL"] = "sqlite:///./placeholder.db"

import pytest
from fastapi.testclient import TestClient

from app.core.telegram_auth import build_init_data
from app.database import session as db
from app.services import subscriptions


@pytest.fixture()
def client(tmp_path):
    db.configure(f"sqlite:///{tmp_path/'dabber-test.db'}")
    db.create_all()
    with db.session_scope() as s:
        subscriptions.seed_plans(s)
    from app.main import create_app

    app = create_app()
    with TestClient(app) as test_client:
        yield test_client


def unique_email(prefix: str = "user") -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}@example.com"


@pytest.fixture()
def account(client):
    """A registered owner with one workspace, ready to use."""
    email = unique_email()
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "تاجر تجريبي",
            "password": "strong-pass-123",
            "email": email,
            "workspace_name": "متجر الاختبار",
        },
    )
    assert response.status_code == 201, response.text
    data = response.json()
    return {
        "email": email,
        "password": "strong-pass-123",
        "data": data,
        "user": data["user"],
        "workspace": data["workspace"],
        "headers": {"Authorization": f"Bearer {data['tokens']['access_token']}"},
    }


@pytest.fixture()
def api(account, client):
    """Convenience wrapper: authorized calls inside the account's workspace."""
    headers = dict(account["headers"])
    headers["X-Workspace-Id"] = account["workspace"]["id"]

    class Api:
        def __init__(self, client: TestClient):
            self.client = client

        def get(self, url, **kw):
            return self.client.get(url, headers=headers, **kw)

        def post(self, url, **kw):
            return self.client.post(url, headers=headers, **kw)

        def patch(self, url, **kw):
            return self.client.patch(url, headers=headers, **kw)

        def put(self, url, **kw):
            return self.client.put(url, headers=headers, **kw)

        def delete(self, url, **kw):
            return self.client.delete(url, headers=headers, **kw)

    return Api(client)


@pytest.fixture()
def telegram_init():
    def _build(telegram_id: int = 777000111, age_seconds: int = 0, tamper: bool = False) -> str:
        import time

        token = os.environ["TELEGRAM_BOT_TOKEN"]
        user = {"id": telegram_id, "first_name": "خالد", "username": "khaled"}
        init_data = build_init_data(token, user, auth_date=int(time.time()) - age_seconds)
        if tamper:
            init_data = init_data.replace("first_name", "first_nam3")
        return init_data

    return _build


@pytest.fixture()
def admin_headers(client):
    response = client.post(
        "/api/v1/admin/auth/login",
        json={"email": "admin@dabber.test", "password": "admin-test-password"},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture()
def upgrade_workspace(client, admin_headers):
    def _upgrade(workspace_id: str, plan: str = "pro", days: int = 30):
        response = client.post(
            f"/api/v1/admin/subscriptions/{workspace_id}/activate",
            headers=admin_headers,
            json={"plan_code": plan, "days": days, "note": "pytest"},
        )
        assert response.status_code == 200, response.text
        return response.json()

    return _upgrade
