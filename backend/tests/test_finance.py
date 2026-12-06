"""Finance: expenses, profit math, revenue vs cash vs receivables."""
from __future__ import annotations


def _sale(api, product_id, quantity=2, paid=None, status="completed"):
    payload = {"items": [{"product_id": product_id, "quantity": quantity}], "status": status}
    if paid is not None:
        payload["paid_amount"] = paid
    return api.post("/api/v1/sales", json=payload).json()


def test_expense_creation_and_listing(api):
    category = api.get("/api/v1/expense-categories").json()[0]
    response = api.post(
        "/api/v1/expenses",
        json={"amount": "350.00", "description": "فاتورة كهرباء", "category_id": category["id"]},
    )
    assert response.status_code == 201, response.text
    assert response.json()["amount"] == "350.00"
    assert api.get("/api/v1/expenses").json()["total"] == 1


def test_expense_rejects_non_positive_amount(api):
    assert api.post("/api/v1/expenses", json={"amount": "0"}).status_code == 422


def test_profit_report_distinguishes_profit_cash_and_receivables(api):
    product = api.post(
        "/api/v1/products",
        json={"name": "تيشيرت", "sale_price": "250.00", "cost_price": "150.00", "quantity": 10},
    ).json()
    _sale(api, product["id"], quantity=2)
    _sale(api, product["id"], quantity=1, status="pending", paid="100.00")
    category = api.get("/api/v1/expense-categories").json()[0]
    api.post("/api/v1/expenses", json={"amount": "50.00", "description": "شحن", "category_id": category["id"]})

    report = api.get("/api/v1/reports/profit?days=30").json()
    assert report["net_revenue"] == "750.00"
    assert report["cogs"] == "450.00"
    assert report["gross_profit"] == "300.00"
    assert report["expenses"] == "50.00"
    assert report["net_profit"] == "250.00"
    assert report["cash_in"] == "600.00"
    assert report["receivables"] == "150.00"
    assert report["cash_balance"] == "550.00"
    assert report["method"]


def test_dashboard_reports_today_activity(api):
    product = api.post(
        "/api/v1/products", json={"name": "كاب", "sale_price": 100, "cost_price": 40, "quantity": 5}
    ).json()
    _sale(api, product["id"], quantity=2)
    dashboard = api.get("/api/v1/reports/dashboard").json()
    assert dashboard["today"]["sales_count"] == 1
    assert dashboard["today"]["sales_total"] == "200.00"
    assert dashboard["products_count"] == 1
    assert len(dashboard["sales_series"]) == 14
    assert dashboard["recent_sales"][0]["total"] == "200.00"


def test_sales_report_lists_top_products(api):
    product = api.post(
        "/api/v1/products", json={"name": "شاحن", "sale_price": 300, "cost_price": 100, "quantity": 10}
    ).json()
    _sale(api, product["id"], quantity=3)
    report = api.get("/api/v1/reports/sales?days=30").json()
    assert report["totals"]["sales_count"] == 1
    assert report["top_products"][0]["name"] == "شاحن"
    assert report["top_products"][0]["revenue"] == "900.00"


def test_expenses_breakdown_by_category(api):
    category = api.get("/api/v1/expense-categories").json()[0]
    api.post("/api/v1/expenses", json={"amount": "100", "description": "أ", "category_id": category["id"]})
    api.post("/api/v1/expenses", json={"amount": "150", "description": "ب", "category_id": category["id"]})
    breakdown = api.get("/api/v1/reports/expenses?days=30").json()
    assert breakdown["total"] == "250.00"
    assert breakdown["items"][0]["amount"] == "250.00"
