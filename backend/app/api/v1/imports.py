"""File import: preview then confirm (products, customers)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from sqlalchemy import select

from app.api.deps import require
from app.core.config import settings
from app.core.errors import ValidationError
from app.core.permissions import Permission
from app.models.system import ImportJob
from app.services import imports
from app.services.context import Ctx

router = APIRouter(prefix="/imports", tags=["imports"])


def _job(job: ImportJob) -> dict:
    return {
        "id": job.id,
        "kind": job.kind,
        "filename": job.filename,
        "status": job.status,
        "rows_total": job.rows_total,
        "rows_ok": job.rows_ok,
        "rows_failed": job.rows_failed,
        "preview": job.preview,
        "errors": job.errors,
        "created_at": job.created_at,
    }


@router.post("/preview", status_code=201)
async def preview(
    kind: str = Form(...),
    file: UploadFile = File(...),
    ctx: Ctx = Depends(require(Permission.PRODUCT_WRITE)),
):
    content = await file.read()
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise ValidationError(f"حجم الملف أكبر من {settings.max_upload_mb} ميجا")
    if not content:
        raise ValidationError("الملف فاضي")
    job = imports.preview(
        ctx.session, ctx.workspace_id, user_id=ctx.user_id, kind=kind,
        filename=file.filename or "upload.csv", content=content,
    )
    return _job(job)


@router.post("/{job_id}/confirm")
def confirm(job_id: str, ctx: Ctx = Depends(require(Permission.PRODUCT_WRITE))):
    job = imports.confirm(ctx.session, ctx.workspace_id, job_id, user_id=ctx.user_id)
    return _job(job)


@router.get("")
def list_jobs(
    limit: int = Query(default=20, ge=1, le=100),
    ctx: Ctx = Depends(require(Permission.PRODUCT_READ)),
):
    rows = ctx.session.execute(
        select(ImportJob).where(ImportJob.workspace_id == ctx.workspace_id)
        .order_by(ImportJob.created_at.desc()).limit(limit)
    ).scalars().all()
    return {"items": [_job(j) for j in rows]}
