"""Turns every error into the P3 error body. Stack traces go to the log, never to the caller."""

import logging
from collections.abc import Mapping
from datetime import UTC, datetime
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError
from starlette.exceptions import HTTPException

from app.core.logging import request_id_var
from app.core.middleware import REQUEST_ID_HEADER
from app.schemas.errors import ApiErrorBody, FieldError

log = logging.getLogger(__name__)


class ApiError(Exception):
    """Raise this from any module: raise ApiError(415, "UNSUPPORTED_FILE", "Use PDF or TXT")."""

    def __init__(
        self,
        status: int,
        code: str,
        message: str,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.headers = headers


def error_response(
    request: Request,
    status: int,
    code: str,
    message: str,
    fields: list[FieldError] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    request_id = request_id_var.get()
    body = ApiErrorBody(
        timestamp=datetime.now(UTC),
        status=status,
        code=code,
        message=message,
        path=request.url.path,
        traceId=request_id,
        fieldErrors=fields or [],
    )
    return JSONResponse(
        body.model_dump(mode="json"),
        status_code=status,
        headers={**(headers or {}), REQUEST_ID_HEADER: request_id},
    )


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def api_error(request: Request, error: ApiError) -> JSONResponse:
        return error_response(
            request, error.status, error.code, error.message, headers=error.headers
        )

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error: HTTPException) -> JSONResponse:
        status = HTTPStatus(error.status_code)
        return error_response(
            request, status, status.name, str(error.detail), headers=error.headers
        )

    # FastAPI answers 422 by default. P3 and the design doc use 400.
    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, error: RequestValidationError) -> JSONResponse:
        fields = [
            FieldError(field=".".join(str(part) for part in e["loc"][1:]), message=e["msg"])
            for e in error.errors()
        ]
        return error_response(
            request, 400, "VALIDATION_FAILED", "Request validation failed", fields
        )

    # The database is down or unreachable. Log only the type: the text can hold SQL values.
    @app.exception_handler(OperationalError)
    async def database_down(request: Request, error: OperationalError) -> JSONResponse:
        log.error("Database error on %s: %s", request.url.path, type(error.orig).__name__)
        return error_response(request, 503, "DATABASE_UNAVAILABLE", "Try again in a moment")

    @app.exception_handler(Exception)
    async def unexpected(request: Request, error: Exception) -> JSONResponse:
        log.error("Unexpected error on %s", request.url.path, exc_info=error)
        return error_response(request, 500, "INTERNAL_ERROR", "Unexpected error")
