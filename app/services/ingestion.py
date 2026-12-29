"""Accepts an uploaded document: check, find duplicates, store, and queue it for the worker."""

import hashlib
import json
import logging
from dataclasses import dataclass

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.repositories.documents import DocumentRepository
from app.repositories.models import Document, DocumentStatus, IngestionJob, Visibility, new_id
from app.repositories.storage import LocalStorage
from app.services.file_validation import check_file, clean_file_name

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class UploadResult:
    document: Document
    duplicate: bool


class IngestionService:
    def __init__(self, session: Session, storage: LocalStorage) -> None:
        self.session = session
        self.storage = storage
        self.documents = DocumentRepository(session)

    def upload(
        self,
        *,
        file_name: str | None,
        content: bytes,
        source_type: str,
        course_id: str | None,
        visibility: Visibility,
        uploaded_by: str,
    ) -> UploadResult:
        name = clean_file_name(file_name)
        extension = check_file(name, content)
        checksum = hashlib.sha256(content).hexdigest()
        scope = json.dumps([name.lower(), course_id, visibility.value])
        scope_key = hashlib.sha256(scope.encode()).hexdigest()

        # Two uploads of one file at the same moment want the same version number. The unique
        # key lets one win. The other tries again and then sees the first one.
        for _ in range(3):
            existing = self.documents.find_duplicate(checksum, course_id, visibility.value)
            if existing is not None:
                log.info("Duplicate upload of document %s", existing.id)
                return UploadResult(existing, duplicate=True)

            document_id = new_id()
            document = Document(
                id=document_id,
                source_name=name,
                source_type=source_type,
                course_id=course_id,
                visibility=visibility.value,
                scope_key=scope_key,
                version=self.documents.next_version(scope_key),
                checksum=checksum,
                status=DocumentStatus.QUEUED.value,
                object_key=f"documents/{document_id}.{extension}",
                uploaded_by=uploaded_by,
            )
            if self._store(document, content):
                log.info("Document %s v%s queued by %s", document.id, document.version, uploaded_by)
                return UploadResult(document, duplicate=False)
        raise ApiError(409, "UPLOAD_CONFLICT", "This file is being uploaded already. Try again")

    def _store(self, document: Document, content: bytes) -> bool:
        """Saves the file, then the rows. No file is left behind when the rows fail."""
        key = document.object_key
        self.storage.save(key, content)
        try:
            self.session.add(document)
            self.session.flush()
            self.session.add(
                IngestionJob(document_id=document.id, status=DocumentStatus.QUEUED.value)
            )
            self.session.commit()
        except IntegrityError:
            self.session.rollback()
            self.storage.delete(key)
            return False
        except Exception:
            self.session.rollback()
            self.storage.delete(key)
            raise
        return True

    def get(self, document_id: str) -> Document:
        document = self.documents.get(document_id)
        if document is None or document.status == DocumentStatus.DELETED:
            raise ApiError(404, "DOCUMENT_NOT_FOUND", "Document not found")
        return document
