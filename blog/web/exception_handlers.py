from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from blog.schemas.common import ApiErrorDetail, error_response

logger = logging.getLogger(__name__)

STATUS_CODE_TO_ERROR_CODE = {
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    409: "CONFLICT",
    422: "REQUEST_VALIDATION_ERROR",
    500: "INTERNAL_SERVER_ERROR",
}


def _build_error_code(status_code: int) -> str:
    return STATUS_CODE_TO_ERROR_CODE.get(status_code, f"HTTP_{status_code}")


def _serialize_http_detail(detail: Any) -> list[ApiErrorDetail]:
    if isinstance(detail, list):
        errors: list[ApiErrorDetail] = []
        for item in detail:
            if isinstance(item, dict):
                errors.append(
                    ApiErrorDetail(
                        field=str(item.get("field")) if item.get("field") is not None else None,
                        message=str(item.get("message") or item.get("msg") or "Request failed"),
                        type=str(item.get("type")) if item.get("type") is not None else None,
                    )
                )
            else:
                errors.append(ApiErrorDetail(message=str(item)))
        return errors

    if isinstance(detail, dict):
        return [
            ApiErrorDetail(
                field=str(detail.get("field")) if detail.get("field") is not None else None,
                message=str(detail.get("message") or detail.get("detail") or "Request failed"),
                type=str(detail.get("type")) if detail.get("type") is not None else None,
            )
        ]

    if detail is None or isinstance(detail, str):
        return []

    return [ApiErrorDetail(message=str(detail))]


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    async def http_exception_handler(_: Request, exc: HTTPException) -> JSONResponse:
        message = exc.detail if isinstance(exc.detail, str) else "Request failed"
        payload = error_response(
            message=message,
            code=_build_error_code(exc.status_code),
            errors=_serialize_http_detail(exc.detail),
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=payload.model_dump(mode="json"),
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def request_validation_exception_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [
            ApiErrorDetail(
                field=".".join(str(part) for part in error["loc"]),
                message=error["msg"],
                type=error["type"],
            )
            for error in exc.errors()
        ]
        payload = error_response(
            message="Request validation failed",
            code=_build_error_code(422),
            errors=errors,
        )
        return JSONResponse(status_code=422, content=payload.model_dump(mode="json"))

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled application error", exc_info=exc)
        payload = error_response(
            message="Internal server error",
            code=_build_error_code(500),
        )
        return JSONResponse(status_code=500, content=payload.model_dump(mode="json"))
