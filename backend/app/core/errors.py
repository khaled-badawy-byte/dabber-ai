"""Typed application errors + JSON error handlers."""
from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("dabber.errors")


class AppError(Exception):
    status_code = 400
    code = "bad_request"
    default_message = "طلب غير صالح"

    def __init__(self, message: str | None = None, **details: Any) -> None:
        self.message = message or self.default_message
        self.details = details
        super().__init__(self.message)


class AuthError(AppError):
    status_code = 401
    code = "unauthorized"
    default_message = "محتاج تسجيل دخول صحيح"


class PermissionDeniedError(AppError):
    status_code = 403
    code = "forbidden"
    default_message = "مالكش صلاحية للعملية دي"


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"
    default_message = "مش لاقي العنصر المطلوب"


class ConflictError(AppError):
    status_code = 409
    code = "conflict"
    default_message = "العملية متعارضة مع بيانات موجودة"


class ValidationError(AppError):
    status_code = 422
    code = "validation_error"
    default_message = "بيانات غير مكتملة أو غير صحيحة"


class RateLimitError(AppError):
    status_code = 429
    code = "rate_limited"
    default_message = "عدد الطلبات كبير، جرب بعد شوية"


class QuotaError(AppError):
    status_code = 402
    code = "plan_limit_reached"
    default_message = "وصلت لحد الخطة الحالية"


class AIUnavailableError(AppError):
    status_code = 503
    code = "ai_disabled"
    default_message = "ميزات الذكاء الاصطناعي غير مفعّلة على السيرفر"


class PaymentNotConfiguredError(AppError):
    status_code = 400
    code = "payment_not_configured"
    default_message = "الدفع الإلكتروني غير مفعّل حاليًا"


def _payload(code: str, message: str, details: dict | None = None) -> dict:
    body: dict[str, Any] = {"error": {"code": code, "message": message}}
    if details:
        body["error"]["details"] = details
    return body


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError):
        return JSONResponse(
            status_code=exc.status_code,
            content=_payload(exc.code, exc.message, exc.details),
        )

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        from fastapi.encoders import jsonable_encoder

        return JSONResponse(
            status_code=422,
            content=_payload(
                "validation_error", "بيانات غير صحيحة",
                {"errors": jsonable_encoder(exc.errors())},
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content=_payload("http_error", str(exc.detail)),
        )

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        log.exception("unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content=_payload("internal_error", "حصل خطأ غير متوقع، والفريق سجّل التفاصيل"),
        )
