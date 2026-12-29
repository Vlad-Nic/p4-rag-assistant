from datetime import datetime

from pydantic import BaseModel

from app.repositories.models import DocumentStatus, Visibility


class DocumentAccepted(BaseModel):
    document_id: str
    status: DocumentStatus
    version: int
    duplicate: bool
    status_url: str


class DocumentStatusResponse(BaseModel):
    document_id: str
    status: DocumentStatus
    version: int
    source_name: str
    source_type: str
    course_id: str | None
    visibility: Visibility
    created_at: datetime
    updated_at: datetime
