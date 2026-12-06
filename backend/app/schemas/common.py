"""Shared schema types."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, PlainSerializer

from app.core.utils import money, qty

T = TypeVar("T")

Money = Annotated[
    Decimal,
    PlainSerializer(lambda v: str(money(v)), return_type=str, when_used="json"),
]
Qty = Annotated[
    Decimal,
    PlainSerializer(lambda v: str(qty(v)), return_type=str, when_used="json"),
]


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    limit: int
    offset: int


class Ok(BaseModel):
    ok: bool = True
    message: str | None = None


class Timestamped(ORMModel):
    id: str
    created_at: datetime
    updated_at: datetime
