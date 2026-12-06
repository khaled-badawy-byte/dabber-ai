"""Products, categories, inventory summary, stock adjustments and purchases."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_ctx, get_session, require
from app.core.config import settings
from app.core.errors import ValidationError
from app.core.permissions import Permission
from app.core.utils import utcnow
from app.models.enums import StockMovementType
from app.schemas.business import (
    CategoryIn,
    CategoryOut,
    MovementOut,
    ProductIn,
    ProductOut,
    ProductUpdateIn,
    PurchaseIn,
    StockAdjustIn,
)
from app.services import inventory
from app.services.context import Ctx

router = APIRouter(tags=["products"])
ALLOWED_IMAGE_TYPES = {
    "image/png": b"\x89PNG\r\n\x1a\n",
    "image/jpeg": b"\xff\xd8\xff",
    "image/webp": b"RIFF",
}


@router.get("/products")
def list_products(
    q: str | None = None,
    category_id: str | None = None,
    status: str | None = None,
    low_stock: bool = False,
    out_of_stock: bool = False,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: Ctx = Depends(require(Permission.PRODUCT_READ)),
) -> dict:
    items, total = inventory.list_products(
        ctx.session, ctx.workspace_id, q=q, category_id=category_id, status=status,
        low_stock=low_stock, out_of_stock=out_of_stock, limit=limit, offset=offset,
    )
    return {
        "items": [ProductOut.model_validate(p) for p in items],
        "total": total, "limit": limit, "offset": offset,
    }


@router.post("/products", response_model=ProductOut, status_code=201)
def create_product(
    payload: ProductIn,
    ctx: Ctx = Depends(require(Permission.PRODUCT_WRITE)),
):
    product = inventory.create_product(
        ctx.session, ctx.workspace_id, user_id=ctx.user_id, **payload.model_dump()
    )
    return ProductOut.model_validate(product)


@router.get("/products/{product_id}", response_model=ProductOut)
def get_product(product_id: str, ctx: Ctx = Depends(require(Permission.PRODUCT_READ))):
    return ProductOut.model_validate(inventory.get_product(ctx.session, ctx.workspace_id, product_id))


@router.patch("/products/{product_id}", response_model=ProductOut)
def update_product(
    product_id: str,
    payload: ProductUpdateIn,
    ctx: Ctx = Depends(require(Permission.PRODUCT_WRITE)),
):
    product = inventory.update_product(
        ctx.session, ctx.workspace_id, product_id, user_id=ctx.user_id,
        **payload.model_dump(exclude_unset=True),
    )
    return ProductOut.model_validate(product)


@router.delete("/products/{product_id}")
def delete_product(product_id: str, ctx: Ctx = Depends(require(Permission.PRODUCT_WRITE))) -> dict:
    inventory.archive_product(ctx.session, ctx.workspace_id, product_id, user_id=ctx.user_id)
    return {"ok": True, "message": "المنتج اتأرشف وحركاته محفوظة"}


@router.post("/products/{product_id}/image", response_model=ProductOut)
async def upload_image(
    product_id: str,
    file: UploadFile = File(...),
    ctx: Ctx = Depends(require(Permission.PRODUCT_WRITE)),
):
    content = await file.read()
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise ValidationError(f"حجم الصورة أكبر من {settings.max_upload_mb} ميجا")
    signature = ALLOWED_IMAGE_TYPES.get(file.content_type or "")
    if signature is None or not content.startswith(signature):
        raise ValidationError("الملف مش صورة PNG أو JPG أو WEBP صالحة")
    suffix = Path(file.filename or "img.png").suffix or ".png"
    target_dir = settings.upload_path / "products"
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"{product_id}-{int(utcnow().timestamp())}{suffix}"
    target.write_bytes(content)
    product = inventory.update_product(
        ctx.session, ctx.workspace_id, product_id, user_id=ctx.user_id,
        image_url=f"/uploads/products/{target.name}",
    )
    return ProductOut.model_validate(product)


@router.get("/products/{product_id}/movements")
def product_movements(
    product_id: str,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: Ctx = Depends(require(Permission.INVENTORY_READ)),
) -> dict:
    inventory.get_product(ctx.session, ctx.workspace_id, product_id)
    rows = inventory.movements(ctx.session, ctx.workspace_id, product_id=product_id, limit=limit, offset=offset)
    return {"items": [MovementOut.model_validate(m) for m in rows]}


@router.get("/categories", response_model=list[CategoryOut])
def list_categories(ctx: Ctx = Depends(require(Permission.PRODUCT_READ))):
    return [CategoryOut.model_validate(c) for c in inventory.categories(ctx.session, ctx.workspace_id)]


@router.post("/categories", response_model=CategoryOut, status_code=201)
def create_category(payload: CategoryIn, ctx: Ctx = Depends(require(Permission.PRODUCT_WRITE))):
    category = inventory.create_category(
        ctx.session, ctx.workspace_id, payload.name, payload.description
    )
    return CategoryOut.model_validate(category)


@router.get("/inventory/summary")
def inventory_summary(ctx: Ctx = Depends(require(Permission.INVENTORY_READ))) -> dict:
    summary = inventory.inventory_summary(ctx.session, ctx.workspace_id)
    return {k: (str(v) if hasattr(v, "as_tuple") else v) for k, v in summary.items()}


@router.get("/inventory/movements")
def list_movements(
    product_id: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: Ctx = Depends(require(Permission.INVENTORY_READ)),
) -> dict:
    rows = inventory.movements(
        ctx.session, ctx.workspace_id, product_id=product_id, limit=limit, offset=offset
    )
    return {"items": [MovementOut.model_validate(m) for m in rows]}


@router.post("/inventory/adjust", response_model=MovementOut)
def adjust_stock(payload: StockAdjustIn, ctx: Ctx = Depends(require(Permission.INVENTORY_ADJUST))):
    movement_type = payload.type
    if movement_type not in {t.value for t in StockMovementType}:
        raise ValidationError("نوع الحركة غير معروف")
    movement = inventory.adjust_stock(
        ctx.session, ctx.workspace_id, payload.product_id, delta=payload.delta,
        movement_type=movement_type, reason=payload.reason, user_id=ctx.user_id,
    )
    return MovementOut.model_validate(movement)


@router.post("/inventory/purchase")
def record_purchase(payload: PurchaseIn, ctx: Ctx = Depends(require(Permission.INVENTORY_ADJUST))) -> dict:
    movement, expense = inventory.record_purchase(
        ctx.session, ctx.workspace_id, payload.product_id, quantity=payload.quantity,
        unit_cost=payload.unit_cost, user_id=ctx.user_id, supplier_id=payload.supplier_id,
        create_expense=payload.create_expense,
    )
    return {
        "movement": MovementOut.model_validate(movement),
        "expense_id": expense.id if expense else None,
        "expense_amount": str(expense.amount) if expense else None,
    }
