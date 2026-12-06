"""Small shared helpers: time, money and Arabic-friendly number parsing."""
from __future__ import annotations

import re
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

TWO = Decimal("0.01")
THREE = Decimal("0.001")

ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def utcnow() -> datetime:
    """Naive UTC timestamp (stored the same way in SQLite and PostgreSQL)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")


def money(value) -> Decimal:
    """Quantize a monetary value to 2 decimals, half-up. Never returns float."""
    if isinstance(value, Decimal):
        d = value
    else:
        d = Decimal(str(value))
    return d.quantize(TWO, rounding=ROUND_HALF_UP)


def qty(value) -> Decimal:
    if isinstance(value, Decimal):
        d = value
    else:
        d = Decimal(str(value))
    return d.quantize(THREE, rounding=ROUND_HALF_UP)


def parse_amount(raw: str | int | float | Decimal) -> Decimal:
    """Parse '1,250.50', '١٢٥٠', '1250 ج.م' into a Decimal."""
    if isinstance(raw, Decimal):
        return raw
    if isinstance(raw, (int, float)):
        return Decimal(str(raw))
    text = str(raw).translate(ARABIC_DIGITS)
    text = re.sub(r"[^\d.\-]", "", text.replace(",", ""))
    if not text or text in {"-", ".", "-."}:
        raise InvalidOperation(f"cannot parse amount from {raw!r}")
    return Decimal(text)


def pct(part: Decimal, whole: Decimal) -> Decimal:
    if not whole:
        return Decimal("0.00")
    return money((part / whole) * Decimal("100"))


def month_range(day: date) -> tuple[date, date]:
    start = day.replace(day=1)
    if start.month == 12:
        end = start.replace(year=start.year + 1, month=1)
    else:
        end = start.replace(month=start.month + 1)
    return start, end


def day_bounds(day: date) -> tuple[datetime, datetime]:
    start = datetime(day.year, day.month, day.day)
    end = start + __import__("datetime").timedelta(days=1)
    return start, end
