"""Idempotency keys: the same request twice must never double-post."""
from __future__ import annotations

import hashlib
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.system import IdempotencyKey


def request_hash(payload: dict) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, default=str).encode()
    ).hexdigest()


def find(session: Session, workspace_id: str, key: str) -> IdempotencyKey | None:
    return session.execute(
        select(IdempotencyKey).where(
            IdempotencyKey.workspace_id == workspace_id, IdempotencyKey.key == key
        )
    ).scalar_one_or_none()


def remember(
    session: Session,
    *,
    workspace_id: str,
    key: str,
    endpoint: str,
    payload: dict,
    response: dict,
    status_code: int = 200,
) -> IdempotencyKey:
    row = IdempotencyKey(
        workspace_id=workspace_id,
        key=key,
        endpoint=endpoint,
        request_hash=request_hash(payload),
        response=response,
        status_code=status_code,
    )
    session.add(row)
    session.flush()
    return row
