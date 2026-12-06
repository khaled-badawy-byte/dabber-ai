"""AI agent: disabled by default, tool calling, confirmation before writes."""
from __future__ import annotations

from app.ai.config import AIConfig
from app.ai.provider import AIResponse, ToolCall
from tests.conftest import unique_email


def _fake_ai(monkeypatch, responses):
    class FakeProvider:
        def __init__(self, queue):
            self.queue = list(queue)

        def chat(self, messages, tools=None):
            return self.queue.pop(0)

    fake = FakeProvider(responses)
    monkeypatch.setattr("app.ai.agent.get_provider", lambda cfg: fake)
    monkeypatch.setattr(
        "app.ai.agent.ai_config.load_config",
        lambda session=None: AIConfig(
            provider="openai", base_url="http://fake", api_key="test-key",
            model="test-model", timeout=5, max_tokens=256, temperature=0.0,
        ),
    )
    return fake


def test_ai_status_reports_disabled_without_key(api):
    body = api.get("/api/v1/ai/status").json()
    assert body["enabled"] is False
    assert body["can_use"] is True
    assert "غير مفعّلة" in body["message"]


def test_chat_without_key_returns_503_and_system_still_works(api):
    response = api.post("/api/v1/ai/chat", json={"message": "إيه أكتر منتج بيحقق ربح؟"})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "ai_disabled"
    assert api.post("/api/v1/products", json={"name": "أ", "sale_price": 10}).status_code == 201


def test_marketing_without_key_returns_503(api):
    response = api.post("/api/v1/ai/marketing", json={"kind": "post", "product_name": "تيشيرت"})
    assert response.status_code == 503


def test_sensitive_tool_requires_confirmation_then_executes(api, monkeypatch):
    product = api.post(
        "/api/v1/products", json={"name": "تيشيرت", "sale_price": 250, "cost_price": 150, "quantity": 5}
    ).json()
    _fake_ai(monkeypatch, [
        AIResponse(tool_calls=[ToolCall(
            id="call-1", name="create_sale",
            arguments={"items": [{"product_id": product["id"], "quantity": 2}]},
        )]),
        AIResponse(text="تم التنفيذ."),
    ])
    response = api.post("/api/v1/ai/chat", json={"message": "بعت قطعتين تيشيرت"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["pending_action"] is not None
    assert "تأكيد" in body["reply"]
    assert api.get(f"/api/v1/products/{product['id']}").json()["quantity"] == "5.000"

    confirmed = api.post(f"/api/v1/ai/confirm/{body['pending_action']['id']}")
    assert confirmed.status_code == 200, confirmed.text
    assert "تم تسجيل البيعة" in confirmed.json()["reply"]
    assert api.get(f"/api/v1/products/{product['id']}").json()["quantity"] == "3.000"
    assert api.get("/api/v1/sales").json()["total"] == 1


def test_confirmation_can_be_cancelled(api, monkeypatch):
    product = api.post(
        "/api/v1/products", json={"name": "كاب", "sale_price": 100, "quantity": 3}
    ).json()
    _fake_ai(monkeypatch, [
        AIResponse(tool_calls=[ToolCall(
            id="call-2", name="create_sale",
            arguments={"items": [{"product_id": product["id"], "quantity": 1}]},
        )]),
    ])
    body = api.post("/api/v1/ai/chat", json={"message": "بعت كاب"}).json()
    cancelled = api.post(f"/api/v1/ai/cancel/{body['pending_action']['id']}")
    assert cancelled.status_code == 200
    assert api.get(f"/api/v1/products/{product['id']}").json()["quantity"] == "3.000"
    assert api.post(f"/api/v1/ai/confirm/{body['pending_action']['id']}").status_code == 409


def test_read_only_tool_runs_without_confirmation(api, monkeypatch):
    api.post("/api/v1/products", json={"name": "شاحن", "sale_price": 300, "quantity": 2})
    _fake_ai(monkeypatch, [
        AIResponse(tool_calls=[ToolCall(id="c1", name="search_products", arguments={"query": "شاحن"})]),
        AIResponse(text="عندك شاحن بكمية 2."),
    ])
    body = api.post("/api/v1/ai/chat", json={"message": "عندي شاحن؟"}).json()
    assert body["pending_action"] is None
    assert body["tool_results"][0]["name"] == "search_products"
    assert body["reply"].startswith("عندك")


def test_ai_use_is_permission_gated(client, account, upgrade_workspace, monkeypatch):
    upgrade_workspace(account["workspace"]["id"])
    headers = {**account["headers"], "X-Workspace-Id": account["workspace"]["id"]}
    viewer_email = unique_email("viewer")
    client.post("/api/v1/auth/register", json={"full_name": "مشاهد", "password": "password123", "email": viewer_email})
    client.post("/api/v1/team", headers=headers, json={"email": viewer_email, "role": "viewer"})
    login = client.post("/api/v1/auth/login", json={"identifier": viewer_email, "password": "password123"}).json()
    viewer_headers = {
        "Authorization": f"Bearer {login['tokens']['access_token']}",
        "X-Workspace-Id": account["workspace"]["id"],
    }
    _fake_ai(monkeypatch, [AIResponse(text="مرحبا")])
    response = client.post("/api/v1/ai/chat", headers=viewer_headers, json={"message": "هاي"})
    assert response.status_code == 403
