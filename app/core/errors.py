"""Turns every error into the P3 error body. Stack traces go to the log, never to the caller."""

import logging
from collections.abc import Mapping
from datetime import UTC, datetime
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.core.logging import request_id_var
from app.core.middleware import REQUEST_ID_HEADER
from app.schemas.errors import ApiErrorBody, FieldError

log = logging.getLogger(__name__)


class ApiError(Exception):
    """Raise this from any module: raise ApiError(415, "UNSUPPORTED_FILE", "Use PDF or TXT")."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def _response(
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
        return _response(request, error.status, error.code, error.message)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error: HTTPException) -> JSONResponse:
        status = HTTPStatus(error.status_code)
        return _response(request, status, status.name, str(error.detail), headers=error.headers)

    # FastAPI answers 422 by default. P3 and the design doc use 400.
    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, error: RequestValidationError) -> JSONResponse:
        fields = [
            FieldError(field=".".join(str(part) for part in e["loc"][1:]), message=e["msg"])
            for e in error.errors()
        ]
        return _response(request, 400, "VALIDATION_FAILED", "Request validation failed", fields)

    @app.exception_handler(Exception)
    async def unexpected(request: Request, error: Exception) -> JSONResponse:
        log.error("Unexpected error on %s", request.url.path, exc_info=error)
        return _response(request, 500, "INTERNAL_ERROR", "Unexpected error")
