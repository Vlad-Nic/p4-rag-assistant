from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile

from app.core.config import Settings, get_settings
from app.core.errors import ApiError
from app.core.security import Principal, require_role
from app.repositories.database import SessionDep
from app.repositories.models import Visibility
from app.repositories.storage import LocalStorage
from app.schemas.documents import DocumentAccepted, DocumentStatusResponse
from app.schemas.errors import ApiErrorBody
from app.services.ingestion import IngestionService

router = APIRouter(
    prefix="/documents",
    tags=["Documents"],
    responses={code: {"model": ApiErrorBody} for code in (400, 401, 403, 503)},
)

SettingsDep = Annotated[Settings, Depends(get_settings)]
Admin = Annotated[Principal, Depends(require_role("ADMIN"))]


def get_ingestion_service(session: SessionDep, settings: SettingsDep) -> IngestionService:
    return IngestionService(session, LocalStorage(settings.storage_dir))


ServiceDep = Annotated[IngestionService, Depends(get_ingestion_service)]


@router.post(
    "",
    status_code=202,
    responses={
        200: {"model": DocumentAccepted, "description": "Already uploaded, nothing new queued"},
        413: {"model": ApiErrorBody},
        415: {"model": ApiErrorBody},
    },
)
def upload_document(
    admin: Admin,
    service: ServiceDep,
    settings: SettingsDep,
    response: Response,
    file: Annotated[UploadFile, File(description="PDF, Markdown, TXT or HTML (UTF-8)")],
    visibility: Annotated[Visibility, Form()] = Visibility.COURSE,
    source_type: Annotated[
        Literal["course_material", "learning_policy", "technical_doc", "learner_guide"], Form()
    ] = "course_material",
    course_id: Annotated[
        UUID | None, Form(description="P3 course ID. Leave out for all courses")
    ] = None,
) -> DocumentAccepted:
    """Admin only. Checks and stores the file, then queues it for processing."""
    limit = settings.max_upload_mb * 1024 * 1024
    content = file.file.read(limit + 1)
    if len(content) > limit:
        raise ApiError(413, "FILE_TOO_LARGE", f"The limit is {settings.max_upload_mb} MB")

    result = service.upload(
        file_name=file.filename,
        content=content,
        source_type=source_type,
        course_id=str(course_id) if course_id else None,
        visibility=visibility,
        uploaded_by=admin.user_id,
    )
    if result.duplicate:
        response.status_code = 200
    document = result.document
    return DocumentAccepted.model_validate(
        {
            "document_id": document.id,
            "status": document.status,
            "version": document.version,
            "duplicate": result.duplicate,
            "status_url": f"/api/v1/documents/{document.id}",
        }
    )


@router.get(
    "/{document_id}",
    dependencies=[Depends(require_role("ADMIN"))],
    responses={404: {"model": ApiErrorBody}},
)
def get_document(document_id: UUID, service: ServiceDep) -> DocumentStatusResponse:
    """Admin only. Shows how far the processing is."""
    document = service.get(str(document_id))
    return DocumentStatusResponse.model_validate(
        {
            "document_id": document.id,
            "status": document.status,
            "version": document.version,
            "source_name": document.source_name,
            "source_type": document.source_type,
            "course_id": document.course_id,
            "visibility": document.visibility,
            "created_at": document.created_at,
            "updated_at": document.updated_at,
        }
    )
