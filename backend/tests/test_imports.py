"""File import: preview, validation, confirm, unsupported types."""
from __future__ import annotations


CSV_CONTENT = "name,sale_price,cost_price,quantity\nتيشيرت أزرق,250,150,10\nكاب أحمر,120,60,5\n"


def test_csv_preview_and_confirm(api):
    preview = api.post(
        "/api/v1/imports/preview",
        files={"file": ("products.csv", CSV_CONTENT.encode("utf-8"), "text/csv")},
        data={"kind": "products"},
    )
    assert preview.status_code == 201, preview.text
    job = preview.json()
    assert job["rows_ok"] == 2
    assert job["status"] == "preview"
    assert api.get("/api/v1/products").json()["total"] == 0

    confirmed = api.post(f"/api/v1/imports/{job['id']}/confirm")
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["rows_ok"] == 2
    products = api.get("/api/v1/products").json()
    assert products["total"] == 2
    assert {p["name"] for p in products["items"]} == {"تيشيرت أزرق", "كاب أحمر"}


def test_import_rejects_unknown_file_type(api):
    response = api.post(
        "/api/v1/imports/preview",
        files={"file": ("notes.txt", b"hello", "text/plain")},
        data={"kind": "products"},
    )
    assert response.status_code == 422


def test_import_flags_duplicate_sku(api):
    api.post("/api/v1/products", json={"name": "موجود", "sale_price": 10, "sku": "DUP-1"})
    csv_content = "name,sale_price,sku\nمنتج جديد,50,DUP-1\n"
    preview = api.post(
        "/api/v1/imports/preview",
        files={"file": ("p.csv", csv_content.encode(), "text/csv")},
        data={"kind": "products"},
    ).json()
    assert preview["rows_ok"] == 0
    assert any("DUP-1" in err for err in preview["errors"])


def test_import_missing_required_column(api):
    preview = api.post(
        "/api/v1/imports/preview",
        files={"file": ("p.csv", b"name\nfoo\n", "text/csv")},
        data={"kind": "products"},
    ).json()
    assert preview["rows_ok"] == 0
    assert any("sale_price" in err for err in preview["errors"])


def test_customers_import(api):
    content = "name,phone\nسعيد,01000000001\n"
    preview = api.post(
        "/api/v1/imports/preview",
        files={"file": ("c.csv", content.encode(), "text/csv")},
        data={"kind": "customers"},
    ).json()
    api.post(f"/api/v1/imports/{preview['id']}/confirm")
    assert api.get("/api/v1/customers").json()["total"] == 1
