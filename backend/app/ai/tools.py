"""The only surface the model can touch: typed tools, no SQL, no code execution.

Each tool declares the permission it needs and whether it is sensitive (needs a
human confirmation before it writes anything).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Callable

from sqlalchemy import or_, select

from app.core.errors import NotFoundError, PermissionDeniedError, ValidationError
from app.core.permissions import Permission
from app.core.utils import money, utcnow
from app.models.catalog import Product
from app.models.crm import Customer
from app.models.enums import PaymentMethod
from app.services import crm, finance, inventory, orders, reports, sales
from app.services.context import Ctx


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict
    permission: Permission
    sensitive: bool
    handler: Callable[[Ctx, dict], dict]
    preview: Callable[[Ctx, dict], dict] | None = None


def _require(args: dict, *keys: str) -> None:
    missing = [k for k in keys if args.get(k) in (None, "", [])]
    if missing:
        raise ValidationError(f"بيانات ناقصة: {', '.join(missing)}")


def _product_payload(ctx: Ctx, args: dict) -> dict:
    return {
        "name": (args.get("name") or "").strip(),
        "sale_price": str(money(args.get("sale_price") or 0)),
        "cost_price": str(money(args.get("cost_price") or 0)),
        "quantity": str(args.get("quantity") or 0),
        "min_quantity": str(args.get("min_quantity") or 0),
        "sku": args.get("sku"),
        "category_id": args.get("category_id"),
    }


# --- read tools --------------------------------------------------------
def _search_products(ctx: Ctx, args: dict) -> dict:
    items, total = inventory.list_products(
        ctx.session, ctx.workspace_id, q=args.get("query"),
        low_stock=bool(args.get("low_stock")), limit=int(args.get("limit") or 10),
    )
    return {
        "count": total,
        "products": [
            {
                "id": p.id, "name": p.name, "sku": p.sku,
                "sale_price": str(money(p.sale_price)), "cost_price": str(money(p.cost_price)),
                "quantity": str(p.quantity), "min_quantity": str(p.min_quantity),
            }
            for p in items
        ],
    }


def _get_inventory(ctx: Ctx, args: dict) -> dict:
    summary = inventory.inventory_summary(ctx.session, ctx.workspace_id)
    return {
        "total_products": summary["total_products"],
        "low_stock_count": summary["low_stock_count"],
        "out_of_stock_count": summary["out_of_stock_count"],
        "stock_value_cost": str(summary["stock_value_cost"]),
        "stock_value_sale": str(summary["stock_value_sale"]),
        "low_stock": summary["low_stock"],
        "out_of_stock": summary["out_of_stock"],
    }


def _search_customer(ctx: Ctx, args: dict) -> dict:
    items, total = crm.list_customers(
        ctx.session, ctx.workspace_id, q=args.get("query"), limit=int(args.get("limit") or 10)
    )
    return {
        "count": total,
        "customers": [
            {"id": c.id, "name": c.name, "phone": c.phone, "address": c.address} for c in items
        ],
    }


def _get_sales_report(ctx: Ctx, args: dict) -> dict:
    start, end = _period(args)
    report = reports.sales_report(ctx.session, ctx.workspace_id, start, end)
    return {
        "period": {"start": start.isoformat(), "end": end.isoformat()},
        "sales_count": report["totals"]["sales_count"],
        "net_revenue": str(report["totals"]["net_revenue"]),
        "gross_revenue": str(report["totals"]["gross_revenue"]),
        "refunds": str(report["totals"]["refunds"]),
        "top_products": report["top_products"][:5],
        "method": report["method"],
    }


def _get_profit_report(ctx: Ctx, args: dict) -> dict:
    start, end = _period(args)
    report = reports.profit_report(ctx.session, ctx.workspace_id, start, end)
    return {
        "period": {"start": start.isoformat(), "end": end.isoformat()},
        "net_revenue": str(report["net_revenue"]),
        "cogs": str(report["cogs"]),
        "gross_profit": str(report["gross_profit"]),
        "expenses": str(report["expenses"]),
        "net_profit": str(report["net_profit"]),
        "cash_balance": str(report["cash_balance"]),
        "receivables": str(report["receivables"]),
        "expenses_by_category": [
            {"category": row["category"], "amount": str(row["amount"])}
            for row in report["expenses_by_category"]
        ],
        "method": report["method"],
    }


def _get_inventory_report(ctx: Ctx, args: dict) -> dict:
    report = reports.inventory_report(ctx.session, ctx.workspace_id)
    return {
        "total_products": report["total_products"],
        "low_stock_count": report["low_stock_count"],
        "out_of_stock_count": report["out_of_stock_count"],
        "stock_value_cost": str(report["stock_value_cost"]),
        "stock_value_sale": str(report["stock_value_sale"]),
        "top_moving": report["top_moving"],
        "method": report["method"],
    }


def _period(args: dict) -> tuple[datetime, datetime]:
    end = utcnow()
    start_raw = args.get("start")
    end_raw = args.get("end")
    try:
        start = datetime.fromisoformat(start_raw) if start_raw else end - timedelta(days=30)
        if end_raw:
            end = datetime.fromisoformat(end_raw)
    except ValueError as exc:
        raise ValidationError("صيغة التاريخ غير صحيحة (YYYY-MM-DD)") from exc
    return start, end


# --- write tools -------------------------------------------------------
def _create_product(ctx: Ctx, args: dict) -> dict:
    payload = _product_payload(ctx, args)
    _require(payload, "name", "sale_price")
    product = inventory.create_product(
        ctx.session, ctx.workspace_id, user_id=ctx.user_id,
        name=payload["name"], sale_price=payload["sale_price"],
        cost_price=payload["cost_price"], quantity=payload["quantity"],
        min_quantity=payload["min_quantity"], sku=payload["sku"],
        category_id=payload["category_id"],
    )
    return {"id": product.id, "name": product.name, "sku": product.sku,
            "sale_price": str(money(product.sale_price)), "quantity": str(product.quantity)}


def _preview_product(ctx: Ctx, args: dict) -> dict:
    payload = _product_payload(ctx, args)
    lines = [
        f"الاسم: {payload['name']}",
        f"سعر البيع: {payload['sale_price']} {ctx.workspace.currency}",
        f"سعر الشراء: {payload['cost_price']} {ctx.workspace.currency}",
        f"الكمية الابتدائية: {payload['quantity']}",
    ]
    return {"title": "إضافة منتج جديد", "lines": lines, "payload": payload}


def _update_product(ctx: Ctx, args: dict) -> dict:
    _require(args, "product_id")
    product = inventory.update_product(
        ctx.session, ctx.workspace_id, args["product_id"], user_id=ctx.user_id,
        sale_price=args.get("sale_price"), cost_price=args.get("cost_price"),
        name=args.get("name"), min_quantity=args.get("min_quantity"),
    )
    return {"id": product.id, "name": product.name,
            "sale_price": str(money(product.sale_price)),
            "cost_price": str(money(product.cost_price))}


def _preview_update_product(ctx: Ctx, args: dict) -> dict:
    _require(args, "product_id")
    product = inventory.get_product(ctx.session, ctx.workspace_id, args["product_id"])
    lines = [f"المنتج: {product.name}"]
    for key, label in (("sale_price", "سعر البيع"), ("cost_price", "سعر الشراء"),
                       ("min_quantity", "الحد الأدنى"), ("name", "الاسم")):
        if args.get(key) is not None:
            lines.append(f"{label}: {getattr(product, key)} ← {args[key]}")
    return {"title": "تعديل منتج", "lines": lines,
            "payload": {"product_id": product.id, **{k: args[k] for k in
                        ("sale_price", "cost_price", "min_quantity", "name") if args.get(k) is not None}}}


def _resolve_product(ctx: Ctx, item: dict) -> str:
    if item.get("product_id"):
        return item["product_id"]
    name = (item.get("product_name") or "").strip()
    if not name:
        raise ValidationError("كل بند لازم يكون له منتج (product_id أو product_name)")
    rows = ctx.session.execute(
        select(Product).where(
            Product.workspace_id == ctx.workspace_id,
            Product.deleted_at.is_(None),
            or_(Product.name.ilike(f"%{name}%"), Product.sku.ilike(f"%{name}%")),
        ).limit(2)
    ).scalars().all()
    if not rows:
        raise NotFoundError(f"مفيش منتج بالاسم ده: {name}")
    if len(rows) > 1:
        raise ValidationError(
            f"في أكتر من منتج بالاسم {name}: " + "، ".join(p.name for p in rows)
        )
    return rows[0].id


def _sale_payload(ctx: Ctx, args: dict) -> dict:
    items = args.get("items") or []
    if not items:
        raise ValidationError("البيعة محتاجة منتجات")
    normalized = []
    for item in items:
        normalized.append({
            "product_id": _resolve_product(ctx, item),
            "quantity": item.get("quantity"),
            "unit_price": item.get("unit_price"),
        })
    return {
        "items": normalized,
        "discount_amount": args.get("discount_amount") or 0,
        "shipping_amount": args.get("shipping_amount") or 0,
        "payment_method": args.get("payment_method") or PaymentMethod.CASH.value,
        "customer_id": args.get("customer_id"),
        "notes": args.get("notes"),
    }


def _create_sale(ctx: Ctx, args: dict) -> dict:
    payload = _sale_payload(ctx, args)
    result = sales.create_sale(
        ctx.session, workspace=ctx.workspace, user_id=ctx.user_id, role=ctx.role,
        **payload,
    )
    return sales.serialize_sale(result.sale, result.invoice)


def _preview_sale(ctx: Ctx, args: dict) -> dict:
    payload = _sale_payload(ctx, args)
    lines = []
    total = Decimal("0.00")
    for item in payload["items"]:
        product = inventory.get_product(ctx.session, ctx.workspace_id, item["product_id"])
        unit = money(item["unit_price"]) if item.get("unit_price") is not None else money(product.sale_price)
        line = money(unit * Decimal(str(item["quantity"] or 0)))
        total += line
        lines.append(f"{product.name} × {item['quantity']} = {line} {ctx.workspace.currency}")
    lines.append(f"الخصم: {payload['discount_amount']} — الشحن: {payload['shipping_amount']}")
    lines.append(f"الإجمالي: {money(total - Decimal(str(payload['discount_amount'] or 0)) + Decimal(str(payload['shipping_amount'] or 0)))} {ctx.workspace.currency}")
    return {"title": "تسجيل عملية بيع", "lines": lines, "payload": payload}


def _create_expense(ctx: Ctx, args: dict) -> dict:
    _require(args, "amount")
    amount = money(args["amount"])
    category_id = args.get("category_id")
    if not category_id and args.get("category_name"):
        name = str(args["category_name"]).strip()
        row = ctx.session.execute(
            select(finance.ExpenseCategory).where(
                finance.ExpenseCategory.workspace_id == ctx.workspace_id,
                finance.ExpenseCategory.name == name,
            )
        ).scalar_one_or_none()
        category_id = row.id if row else finance.create_category(ctx.session, ctx.workspace_id, name).id
    expense = finance.create_expense(
        ctx.session, ctx.workspace_id, user_id=ctx.user_id, amount=amount,
        description=args.get("description") or "", category_id=category_id,
        payment_method=args.get("payment_method") or PaymentMethod.CASH.value,
    )
    return {"id": expense.id, "amount": str(money(expense.amount)),
            "description": expense.description}


def _preview_expense(ctx: Ctx, args: dict) -> dict:
    _require(args, "amount")
    lines = [
        f"المبلغ: {money(args['amount'])} {ctx.workspace.currency}",
        f"الوصف: {args.get('description') or '—'}",
        f"التصنيف: {args.get('category_name') or args.get('category_id') or 'بدون'}",
    ]
    return {"title": "تسجيل مصروف", "lines": lines,
            "payload": {k: args.get(k) for k in ("amount", "description", "category_name", "payment_method")}}


def _create_customer(ctx: Ctx, args: dict) -> dict:
    _require(args, "name")
    customer = crm.create_customer(
        ctx.session, ctx.workspace_id, user_id=ctx.user_id, name=args["name"],
        phone=args.get("phone"), address=args.get("address"), notes=args.get("notes"),
    )
    return {"id": customer.id, "name": customer.name, "phone": customer.phone}


def _preview_customer(ctx: Ctx, args: dict) -> dict:
    _require(args, "name")
    return {
        "title": "إضافة عميل",
        "lines": [f"الاسم: {args['name']}", f"الهاتف: {args.get('phone') or '—'}"],
        "payload": {k: args.get(k) for k in ("name", "phone", "address", "notes")},
    }


def _create_order(ctx: Ctx, args: dict) -> dict:
    payload = _sale_payload(ctx, args)
    order = orders.create_order(
        ctx.session, ctx.workspace_id, user_id=ctx.user_id, items=payload["items"],
        customer_id=payload["customer_id"], discount_amount=payload["discount_amount"],
        shipping_fee=args.get("shipping_fee") or 0,
        delivery_address=args.get("delivery_address"),
        shipping_company=args.get("shipping_company"),
        notes=args.get("notes"),
    )
    return {"id": order.id, "order_number": order.order_number,
            "total": str(money(order.total)), "status": order.status}


def _preview_order(ctx: Ctx, args: dict) -> dict:
    payload = _sale_payload(ctx, args)
    lines = [f"العميل: {payload['customer_id'] or 'بدون'}"]
    for item in payload["items"]:
        product = inventory.get_product(ctx.session, ctx.workspace_id, item["product_id"])
        lines.append(f"{product.name} × {item['quantity']}")
    lines.append(f"الشحن: {args.get('shipping_fee') or 0} {ctx.workspace.currency}")
    lines.append(f"العنوان: {args.get('delivery_address') or '—'}")
    return {"title": "إنشاء طلب", "lines": lines,
            "payload": {**payload, "shipping_fee": args.get("shipping_fee") or 0,
                        "delivery_address": args.get("delivery_address")}}


TOOLS: dict[str, Tool] = {}


def _register(tool: Tool) -> None:
    TOOLS[tool.name] = tool


_register(Tool(
    name="search_products",
    description="ابحث عن منتجات بالاسم أو الكود، أو اعرض المنتجات منخفضة المخزون.",
    parameters={
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "اسم أو كود المنتج"},
            "low_stock": {"type": "boolean", "description": "اعرض المنتجات اللي تحت الحد الأدنى"},
            "limit": {"type": "integer", "minimum": 1, "maximum": 50},
        },
    },
    permission=Permission.PRODUCT_READ, sensitive=False, handler=_search_products,
))
_register(Tool(
    name="get_inventory",
    description="ملخص المخزون: عدد المنتجات، النواقص، وقيمة المخزون.",
    parameters={"type": "object", "properties": {}},
    permission=Permission.INVENTORY_READ, sensitive=False, handler=_get_inventory,
))
_register(Tool(
    name="search_customer",
    description="ابحث عن عميل بالاسم أو رقم الهاتف.",
    parameters={"type": "object", "properties": {
        "query": {"type": "string"}, "limit": {"type": "integer", "minimum": 1, "maximum": 50}}},
    permission=Permission.CUSTOMER_READ, sensitive=False, handler=_search_customer,
))
_register(Tool(
    name="get_sales_report",
    description="تقرير المبيعات في فترة (تاريخ البداية والنهاية YYYY-MM-DD).",
    parameters={"type": "object", "properties": {
        "start": {"type": "string"}, "end": {"type": "string"}}},
    permission=Permission.REPORT_READ, sensitive=False, handler=_get_sales_report,
))
_register(Tool(
    name="get_profit_report",
    description="تقرير الأرباح: الإيراد، التكلفة، الربح الإجمالي، المصروفات، صافي الربح، السيولة، المستحقات.",
    parameters={"type": "object", "properties": {
        "start": {"type": "string"}, "end": {"type": "string"}}},
    permission=Permission.REPORT_READ, sensitive=False, handler=_get_profit_report,
))
_register(Tool(
    name="get_inventory_report",
    description="تقرير المخزون: القيم، النواقص، وأكتر المنتجات حركة.",
    parameters={"type": "object", "properties": {}},
    permission=Permission.REPORT_READ, sensitive=False, handler=_get_inventory_report,
))
_register(Tool(
    name="create_product",
    description="أضف منتج جديد للمخزون (بيحتاج تأكيد المستخدم).",
    parameters={"type": "object", "required": ["name", "sale_price"], "properties": {
        "name": {"type": "string"}, "sale_price": {"type": "number"},
        "cost_price": {"type": "number"}, "quantity": {"type": "number"},
        "min_quantity": {"type": "number"}, "sku": {"type": "string"},
        "category_id": {"type": "string"}}},
    permission=Permission.PRODUCT_WRITE, sensitive=True,
    handler=_create_product, preview=_preview_product,
))
_register(Tool(
    name="update_product",
    description="عدّل بيانات منتج موجود (بيحتاج تأكيد المستخدم).",
    parameters={"type": "object", "required": ["product_id"], "properties": {
        "product_id": {"type": "string"}, "name": {"type": "string"},
        "sale_price": {"type": "number"}, "cost_price": {"type": "number"},
        "min_quantity": {"type": "number"}}},
    permission=Permission.PRODUCT_WRITE, sensitive=True,
    handler=_update_product, preview=_preview_update_product,
))
_register(Tool(
    name="create_sale",
    description="سجّل عملية بيع (بيحتاج تأكيد المستخدم).",
    parameters={"type": "object", "required": ["items"], "properties": {
        "items": {"type": "array", "items": {"type": "object", "properties": {
            "product_id": {"type": "string"}, "product_name": {"type": "string"},
            "quantity": {"type": "number"}, "unit_price": {"type": "number"}}}},
        "discount_amount": {"type": "number"}, "shipping_amount": {"type": "number"},
        "payment_method": {"type": "string",
                           "enum": ["cash", "bank_transfer", "e_wallet", "mixed", "other"]},
        "customer_id": {"type": "string"}, "notes": {"type": "string"}}},
    permission=Permission.SALE_WRITE, sensitive=True,
    handler=_create_sale, preview=_preview_sale,
))
_register(Tool(
    name="create_expense",
    description="سجّل مصروف (بيحتاج تأكيد المستخدم).",
    parameters={"type": "object", "required": ["amount"], "properties": {
        "amount": {"type": "number"}, "description": {"type": "string"},
        "category_name": {"type": "string"}, "category_id": {"type": "string"},
        "payment_method": {"type": "string"}}},
    permission=Permission.EXPENSE_WRITE, sensitive=True,
    handler=_create_expense, preview=_preview_expense,
))
_register(Tool(
    name="create_customer",
    description="أضف عميل جديد (بيحتاج تأكيد المستخدم).",
    parameters={"type": "object", "required": ["name"], "properties": {
        "name": {"type": "string"}, "phone": {"type": "string"},
        "address": {"type": "string"}, "notes": {"type": "string"}}},
    permission=Permission.CUSTOMER_WRITE, sensitive=True,
    handler=_create_customer, preview=_preview_customer,
))
_register(Tool(
    name="create_order",
    description="أنشئ طلب توصيل (بيحتاج تأكيد المستخدم).",
    parameters={"type": "object", "required": ["items"], "properties": {
        "items": {"type": "array", "items": {"type": "object", "properties": {
            "product_id": {"type": "string"}, "product_name": {"type": "string"},
            "quantity": {"type": "number"}, "unit_price": {"type": "number"}}}},
        "customer_id": {"type": "string"}, "shipping_fee": {"type": "number"},
        "delivery_address": {"type": "string"}, "shipping_company": {"type": "string"},
        "notes": {"type": "string"}}},
    permission=Permission.ORDER_WRITE, sensitive=True,
    handler=_create_order, preview=_preview_order,
))


def tool_schemas() -> list[dict]:
    return [
        {"name": tool.name, "description": tool.description, "parameters": tool.parameters}
        for tool in TOOLS.values()
    ]


def check_permission(ctx: Ctx, tool: Tool) -> None:
    if not ctx.can(tool.permission):
        raise PermissionDeniedError(
            f"مالكش صلاحية {tool.permission.value} في المساحة دي"
        )


def execute(ctx: Ctx, name: str, args: dict) -> dict:
    tool = TOOLS.get(name)
    if tool is None:
        raise NotFoundError(f"الأداة {name} غير معروفة")
    check_permission(ctx, tool)
    return tool.handler(ctx, args or {})


def build_preview(ctx: Ctx, name: str, args: dict) -> dict:
    tool = TOOLS.get(name)
    if tool is None or tool.preview is None:
        raise NotFoundError(f"الأداة {name} مش بتدعم المعاينة")
    check_permission(ctx, tool)
    return tool.preview(ctx, args or {})
