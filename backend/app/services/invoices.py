"""Invoice PDF rendering (Arabic shaping + a real embedded font)."""
from __future__ import annotations

import io
from decimal import Decimal

import arabic_reshaper
from bidi.algorithm import get_display
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.core.config import settings
from app.core.utils import money
from app.models.crm import Customer
from app.models.sales import Invoice, Sale
from app.models.user import Workspace

FONT_NAME = "NotoArabic"
_FONTS_READY = False


def _ensure_fonts() -> str:
    global _FONTS_READY
    if _FONTS_READY:
        return FONT_NAME
    regular = settings.fonts_dir / "NotoSansArabic-Regular.ttf"
    bold = settings.fonts_dir / "NotoSansArabic-Bold.ttf"
    pdfmetrics.registerFont(TTFont(FONT_NAME, str(regular)))
    pdfmetrics.registerFont(TTFont(f"{FONT_NAME}-Bold", str(bold if bold.exists() else regular)))
    _FONTS_READY = True
    return FONT_NAME


def ar(text: str) -> str:
    """Shape + bidi-reorder Arabic so ReportLab draws it correctly."""
    if not text:
        return ""
    return get_display(arabic_reshaper.reshape(str(text)))


def render_pdf(
    *, workspace: Workspace, sale: Sale, invoice: Invoice, customer: Customer | None
) -> bytes:
    font = _ensure_fonts()
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        rightMargin=18 * mm, leftMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
        title=f"Invoice {invoice.invoice_number}",
    )
    styles = getSampleStyleSheet()
    title = ParagraphStyle("t", parent=styles["Title"], fontName=f"{font}-Bold", fontSize=20, alignment=2)
    normal = ParagraphStyle("n", parent=styles["Normal"], fontName=font, fontSize=10, alignment=2)
    small = ParagraphStyle("s", parent=normal, fontSize=8.5, textColor=colors.HexColor("#555555"))

    story = [Paragraph(ar(workspace.name), title), Spacer(1, 4)]
    story.append(Paragraph(ar(f"فاتورة رقم {invoice.invoice_number}"), normal))
    story.append(Paragraph(ar(f"التاريخ: {invoice.issued_at.strftime('%Y-%m-%d')}"), normal))
    story.append(Paragraph(ar(f"رقم البيعة: {sale.sale_number}"), normal))
    if customer:
        story.append(Paragraph(ar(f"العميل: {customer.name}"), normal))
        if customer.phone:
            story.append(Paragraph(ar(f"الهاتف: {customer.phone}"), normal))
    story.append(Spacer(1, 10))

    header = [ar("الإجمالي"), ar("سعر الوحدة"), ar("الكمية"), ar("المنتج")]
    data = [header]
    for item in sale.items:
        data.append([
            ar(str(money(item.line_total))),
            ar(str(money(item.unit_price))),
            ar(f"{item.quantity}"),
            ar(item.product_name),
        ])

    table = Table(data, colWidths=[35 * mm, 35 * mm, 22 * mm, 82 * mm])
    table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), font),
        ("FONTSIZE", (0, 0), (-1, -1), 9.5),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1A1F2E")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CCCCCC")),
        ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F5F7FB")]),
    ]))
    story.append(table)
    story.append(Spacer(1, 10))

    totals = [
        (ar("الإجمالي الفرعي"), ar(str(money(sale.subtotal)))),
        (ar("الخصم"), ar(str(money(sale.discount_amount)))),
        (ar("الشحن"), ar(str(money(sale.shipping_amount)))),
        (ar("الإجمالي"), ar(f"{money(sale.total)} {workspace.currency}")),
        (ar("المدفوع"), ar(f"{money(sale.paid_amount)} {workspace.currency}")),
        (ar("المتبقي"), ar(f"{money(sale.due_amount)} {workspace.currency}")),
    ]
    totals_table = Table(totals, colWidths=[40 * mm, 50 * mm], hAlign="LEFT")
    totals_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), font),
        ("FONTSIZE", (0, 0), (-1, -1), 9.5),
        ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
        ("LINEBELOW", (0, 3), (-1, 3), 0.8, colors.HexColor("#4F8EF7")),
    ]))
    story.append(totals_table)
    story.append(Spacer(1, 12))
    story.append(Paragraph(ar(f"طريقة الدفع: {sale.payment_method}"), normal))
    footer = workspace.setting("invoice_footer", "")
    if footer:
        story.append(Paragraph(ar(footer), small))
    story.append(Paragraph(ar("تم إنشاء الفاتورة بواسطة DABBER AI"), small))

    doc.build(story)
    return buffer.getvalue()
