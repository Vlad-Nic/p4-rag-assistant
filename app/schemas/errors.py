from datetime import datetime

from pydantic import BaseModel


class FieldError(BaseModel):
    field: str
    message: str


class ApiErrorBody(BaseModel):
    """Same error body as every P3 service, so the React app handles both the same way."""

    timestamp: datetime
    status: int
    code: str
    message: str
    path: str
    traceId: str
    fieldErrors: list[FieldError] = []
