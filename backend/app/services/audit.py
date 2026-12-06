"""Audit trail for every financial write or sensitive change."""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from app.models.system import AuditLog


def _clean(payload: dict | None) -> dict | None:
    if payload is None:
        return None
    out: dict[str, Any] = {}
    for key, value in payload.items():
        if isinstance(value, (int, float, str, bool)) or value is None:
            out[key] = value
        elif hasattr(value, "isoformat"):
            out[key] = value.isoformat()
        elif isinstance(value, (list, dict)):
            out[key] = json.loads(json.dumps(value, default=str))
        else:
            out[key] = str(value)
    return out


def record(
    session: Session,
    *,
    workspace_id: str | None,
    user_id: str | None,
    action: str,
    entity_type: str,
    entity_id: str | None = None,
    before: dict | None = None,
    after: dict | None = None,
    ip: str | None = None,
    note: str | None = None,
) -> AuditLog:
    entry = AuditLog(
        workspace_id=workspace_id,
        user_id=user_id,
        action=str(action),
        entity_type=entity_type,
        entity_id=entity_id,
        before=_clean(before),
        after=_clean(after),
        ip=ip,
        note=note,
    )
    session.add(entry)
    session.flush()
    return entry
