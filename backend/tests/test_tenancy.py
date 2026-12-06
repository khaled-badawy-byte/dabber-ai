"""Tenant isolation and RBAC: no company can see or touch another's rows."""
from __future__ import annotations

from tests.conftest import unique_email


def _register(client, name="شركة"):
    email = unique_email()
    response = client.post(
        "/api/v1/auth/register",
        json={"full_name": name, "password": "password123", "email": email, "workspace_name": name},
    )
    assert response.status_code == 201
    data = response.json()
    return {
        "email": email,
        "headers": {"Authorization": f"Bearer {data['tokens']['access_token']}"},
        "workspace": data["workspace"],
    }


def test_products_are_invisible_across_workspaces(client):
    first = _register(client, "الأول")
    second = _register(client, "التاني")
    created = client.post(
        "/api/v1/products",
        headers={**first["headers"], "X-Workspace-Id": first["workspace"]["id"]},
        json={"name": "منتج سري", "sale_price": 100, "cost_price": 50, "quantity": 5},
    )
    assert created.status_code == 201
    product_id = created.json()["id"]

    listing = client.get(
        "/api/v1/products",
        headers={**second["headers"], "X-Workspace-Id": second["workspace"]["id"]},
    )
    assert listing.status_code == 200
    assert listing.json()["items"] == []

    direct = client.get(
        f"/api/v1/products/{product_id}",
        headers={**second["headers"], "X-Workspace-Id": second["workspace"]["id"]},
    )
    assert direct.status_code == 404


def test_cannot_use_someone_elses_workspace_header(client):
    first = _register(client, "الأول")
    second = _register(client, "التاني")
    response = client.get(
        "/api/v1/products",
        headers={**second["headers"], "X-Workspace-Id": first["workspace"]["id"]},
    )
    assert response.status_code == 403


def test_sales_and_reports_are_isolated(client):
    first = _register(client, "الأول")
    second = _register(client, "التاني")
    h1 = {**first["headers"], "X-Workspace-Id": first["workspace"]["id"]}
    h2 = {**second["headers"], "X-Workspace-Id": second["workspace"]["id"]}

    product = client.post(
        "/api/v1/products", headers=h1,
        json={"name": "تيشيرت", "sale_price": 250, "cost_price": 150, "quantity": 10},
    ).json()
    sale = client.post(
        "/api/v1/sales", headers=h1,
        json={"items": [{"product_id": product["id"], "quantity": 2}]},
    )
    assert sale.status_code == 201, sale.text

    assert client.get("/api/v1/sales", headers=h2).json()["items"] == []
    dashboard = client.get("/api/v1/reports/dashboard", headers=h2).json()
    assert dashboard["today"]["sales_count"] == 0
    assert float(dashboard["period"]["net_revenue"]) == 0.0


def test_viewer_cannot_write(client, upgrade_workspace):
    owner = _register(client, "مالك")
    upgrade_workspace(owner["workspace"]["id"])
    headers = {**owner["headers"], "X-Workspace-Id": owner["workspace"]["id"]}
    viewer_email = unique_email("viewer")
    client.post(
        "/api/v1/auth/register",
        json={"full_name": "مشاهد", "password": "password123", "email": viewer_email},
    )
    added = client.post(
        "/api/v1/team", headers=headers,
        json={"email": viewer_email, "role": "viewer"},
    )
    assert added.status_code == 201, added.text

    login = client.post(
        "/api/v1/auth/login", json={"identifier": viewer_email, "password": "password123"}
    ).json()
    viewer_headers = {
        "Authorization": f"Bearer {login['tokens']['access_token']}",
        "X-Workspace-Id": owner["workspace"]["id"],
    }
    assert client.get("/api/v1/products", headers=viewer_headers).status_code == 200
    denied = client.post(
        "/api/v1/products", headers=viewer_headers,
        json={"name": "ممنوع", "sale_price": 10},
    )
    assert denied.status_code == 403


def test_employee_cannot_change_prices(client, upgrade_workspace):
    owner = _register(client, "مالك")
    upgrade_workspace(owner["workspace"]["id"])
    headers = {**owner["headers"], "X-Workspace-Id": owner["workspace"]["id"]}
    product = client.post(
        "/api/v1/products", headers=headers,
        json={"name": "كاب", "sale_price": 120, "quantity": 4},
    ).json()

    employee_email = unique_email("emp")
    client.post(
        "/api/v1/auth/register",
        json={"full_name": "موظف", "password": "password123", "email": employee_email},
    )
    client.post("/api/v1/team", headers=headers, json={"email": employee_email, "role": "employee"})
    login = client.post(
        "/api/v1/auth/login", json={"identifier": employee_email, "password": "password123"}
    ).json()
    emp_headers = {
        "Authorization": f"Bearer {login['tokens']['access_token']}",
        "X-Workspace-Id": owner["workspace"]["id"],
    }
    assert client.patch(
        f"/api/v1/products/{product['id']}", headers=emp_headers, json={"sale_price": 1}
    ).status_code == 403
    assert client.post(
        "/api/v1/sales", headers=emp_headers,
        json={"items": [{"product_id": product["id"], "quantity": 1}]},
    ).status_code == 201


def test_role_permissions_are_server_side(client, upgrade_workspace):
    owner = _register(client, "مالك")
    upgrade_workspace(owner["workspace"]["id"])
    headers = {**owner["headers"], "X-Workspace-Id": owner["workspace"]["id"]}
    employee_email = unique_email("emp")
    client.post(
        "/api/v1/auth/register",
        json={"full_name": "موظف", "password": "password123", "email": employee_email},
    )
    client.post("/api/v1/team", headers=headers, json={"email": employee_email, "role": "employee"})
    login = client.post(
        "/api/v1/auth/login", json={"identifier": employee_email, "password": "password123"}
    ).json()
    emp_headers = {
        "Authorization": f"Bearer {login['tokens']['access_token']}",
        "X-Workspace-Id": owner["workspace"]["id"],
    }
    product = client.post(
        "/api/v1/products", headers=headers, json={"name": "تيشيرت", "sale_price": 100, "quantity": 3}
    ).json()
    assert client.post(
        "/api/v1/sales", headers=emp_headers,
        json={"items": [{"product_id": product["id"], "quantity": 1}]},
    ).status_code == 201

    updated = client.patch(
        "/api/v1/team/roles/employee", headers=headers,
        json={"permissions": ["product.read", "sale.read"]},
    )
    assert updated.status_code == 200
    assert client.post(
        "/api/v1/sales", headers=emp_headers,
        json={"items": [{"product_id": product["id"], "quantity": 1}]},
    ).status_code == 403


def test_owner_role_cannot_be_edited(client):
    owner = _register(client, "مالك")
    headers = {**owner["headers"], "X-Workspace-Id": owner["workspace"]["id"]}
    response = client.patch(
        "/api/v1/team/roles/owner", headers=headers, json={"permissions": []}
    )
    assert response.status_code == 403
