"""CSV/XLSX import: preview first, confirm second, log every row result."""
from __future__ import annotations

import csv
import io
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, ValidationError
from app.core.utils import money, qty
from app.models.catalog import Product
from app.models.crm import Customer
from app.models.system import ImportJob
from app.services import audit, inventory

SUPPORTED_KINDS = {"products", "customers"}

PRODUCT_COLUMNS = {
    "name": {"required": True, "aliases": ["name", "الاسم", "اسم المنتج", "product"]},
    "sku": {"required": False, "aliases": ["sku", "الكود", "كود"]},
    "sale_price": {"required": True, "aliases": ["sale_price", "سعر البيع", "السعر"]},
    "cost_price": {"required": False, "aliases": ["cost_price", "سعر الشراء", "التكلفة"]},
    "quantity": {"required": False, "aliases": ["quantity", "الكمية", "qty"]},
    "min_quantity": {"required": False, "aliases": ["min_quantity", "الحد الأدنى"]},
}

CUSTOMER_COLUMNS = {
    "name": {"required": True, "aliases": ["name", "الاسم", "اسم العميل"]},
    "phone": {"required": False, "aliases": ["phone", "الهاتف", "الموبايل", "رقم"]},
    "address": {"required": False, "aliases": ["address", "العنوان"]},
}


def _rows_from_bytes(filename: str, content: bytes) -> list[dict]:
    name = filename.lower()
    if name.endswith((".xlsx", ".xlsm")):
        from openpyxl import load_workbook

        wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            return []
        header = [str(cell).strip() if cell is not None else "" for cell in rows[0]]
        out = []
        for row in rows[1:]:
            if all(cell is None for cell in row):
                continue
            out.append({header[i]: row[i] for i in range(min(len(header), len(row)))})
        return out
    if name.endswith(".csv"):
        text = content.decode("utf-8-sig", errors="replace")
        reader = csv.DictReader(io.StringIO(text))
        return [dict(row) for row in reader]
    raise ValidationError("نوع الملف غير مدعوم. ارفع CSV أو XLSX")


def _map_columns(rows: list[dict], spec: dict) -> tuple[list[dict], list[str]]:
    if not rows:
        return [], ["الملف فاضي"]
    headers = list(rows[0].keys())
    mapping: dict[str, str] = {}
    for field, meta in spec.items():
        for header in headers:
            if header is None:
                continue
            if str(header).strip().lower() in [a.lower() for a in meta["aliases"]]:
                mapping[field] = header
                break
        if meta["required"] and field not in mapping:
            return [], [f"عمود مطلوب ناقص: {field}"]
    mapped = []
    for row in rows:
        mapped.append({field: row.get(header) for field, header in mapping.items()})
    return mapped, []


def preview(
    session: Session, workspace_id: str, *, user_id: str | None, kind: str,
    filename: str, content: bytes,
) -> ImportJob:
    if kind not in SUPPORTED_KINDS:
        raise ValidationError(
            f"الاستيراد متاح للمنتجات والعملاء حاليًا ({', '.join(sorted(SUPPORTED_KINDS))})"
        )
    rows = _rows_from_bytes(filename, content)
    spec = PRODUCT_COLUMNS if kind == "products" else CUSTOMER_COLUMNS
    mapped, errors = _map_columns(rows, spec)

    preview_rows, row_errors = [], list(errors)
    seen = set()
    for index, row in enumerate(mapped[:500], start=2):
        clean, problem = _validate_row(kind, row)
        if problem:
            row_errors.append(f"صف {index}: {problem}")
            continue
        key = (clean.get("sku") or clean.get("name", "")).lower()
        if kind == "products" and key in seen:
            row_errors.append(f"صف {index}: مكرر داخل الملف ({clean['name']})")
            continue
        if kind == "products" and clean.get("sku"):
            exists = session.execute(
                select(Product).where(
                    Product.workspace_id == workspace_id, Product.sku == clean["sku"]
                )
            ).scalar_one_or_none()
            if exists:
                row_errors.append(f"صف {index}: الكود {clean['sku']} موجود بالفعل")
                continue
        seen.add(key)
        preview_rows.append(clean)

    job = ImportJob(
        workspace_id=workspace_id, kind=kind, filename=filename, status="preview",
        rows_total=len(mapped), rows_ok=len(preview_rows),
        rows_failed=len(mapped) - len(preview_rows), preview=preview_rows[:100],
        errors=row_errors[:100], created_by=user_id,
    )
    session.add(job)
    session.flush()
    return job


def _validate_row(kind: str, row: dict) -> tuple[dict, str | None]:
    if kind == "products":
        name = str(row.get("name") or "").strip()
        if not name:
            return {}, "اسم المنتج فاضي"
        try:
            sale_price = money(row.get("sale_price") or 0)
            cost_price = money(row.get("cost_price") or 0)
            quantity = qty(row.get("quantity") or 0)
            min_quantity = qty(row.get("min_quantity") or 0)
        except (InvalidOperation, ValueError, TypeError):
            return {}, "قيمة رقمية غير صالحة"
        if sale_price < 0 or cost_price < 0 or quantity < 0:
            return {}, "قيم سالبة غير مسموحة"
        return {
            "name": name,
            "sku": (str(row.get("sku")).strip() if row.get("sku") else None),
            "sale_price": str(sale_price),
            "cost_price": str(cost_price),
            "quantity": str(quantity),
            "min_quantity": str(min_quantity),
        }, None
    name = str(row.get("name") or "").strip()
    if not name:
        return {}, "اسم العميل فاضي"
    return {
        "name": name,
        "phone": (str(row.get("phone")).strip() if row.get("phone") else None),
        "address": (str(row.get("address")).strip() if row.get("address") else None),
    }, None


def confirm(
    session: Session, workspace_id: str, job_id: str, *, user_id: str | None
) -> ImportJob:
    job = session.execute(
        select(ImportJob).where(ImportJob.workspace_id == workspace_id, ImportJob.id == job_id)
    ).scalar_one_or_none()
    if job is None:
        raise NotFoundError("ملف الاستيراد غير موجود")
    if job.status != "preview":
        raise ValidationError("الاستيراد ده اتنفذ بالفعل")

    created = 0
    errors = list(job.errors)
    for row in job.preview:
        try:
            if job.kind == "products":
                inventory.create_product(
                    session, workspace_id, user_id=user_id, name=row["name"],
                    sale_price=row["sale_price"], cost_price=row["cost_price"],
                    quantity=row["quantity"], min_quantity=row["min_quantity"],
                    sku=row.get("sku"),
                )
            else:
                session.add(
                    Customer(
                        workspace_id=workspace_id, name=row["name"],
                        phone=row.get("phone"), address=row.get("address"),
                    )
                )
                session.flush()
            created += 1
        except Exception as exc:  # row-level failure must not kill the batch
            errors.append(f"{row.get('name')}: {exc}")
    job.rows_ok = created
    job.rows_failed = max(job.rows_total - created, 0)
    job.errors = errors[:100]
    job.status = "imported" if created else "failed"
    session.flush()
    audit.record(
        session, workspace_id=workspace_id, user_id=user_id, action="create",
        entity_type="import_job", entity_id=job.id,
        after={"kind": job.kind, "created": created},
    )
    return job
