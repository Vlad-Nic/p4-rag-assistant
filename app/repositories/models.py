"""Tables for documents and their ingestion jobs."""

import uuid
from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.mysql import DATETIME
from sqlalchemy.orm import Mapped, mapped_column

from app.repositories.database import Base

# MySQL drops the fraction of a second unless the column asks for it.
Timestamp = DateTime().with_variant(DATETIME(fsp=6), "mysql")


def new_id() -> str:
    return str(uuid.uuid4())


def utc_now() -> datetime:
    """UTC without a time zone, because MySQL DATETIME stores none."""
    return datetime.now(UTC).replace(tzinfo=None)


class DocumentStatus(StrEnum):
    RECEIVED = "RECEIVED"
    VALIDATING = "VALIDATING"
    QUEUED = "QUEUED"
    PROCESSING = "PROCESSING"
    INDEXED = "INDEXED"
    REJECTED = "REJECTED"
    FAILED = "FAILED"
    REINDEX_QUEUED = "REINDEX_QUEUED"
    DELETED = "DELETED"


class Visibility(StrEnum):
    COURSE = "course"
    TRAINER = "trainer"


class Document(Base):
    """One uploaded version of a file. A changed file becomes a new row with version + 1."""

    __tablename__ = "documents"
    __table_args__ = (UniqueConstraint("scope_key", "version", name="uk_documents_scope_version"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    source_name: Mapped[str] = mapped_column(String(255))
    source_type: Mapped[str] = mapped_column(String(50))
    course_id: Mapped[str | None] = mapped_column(String(36), index=True)  # None = all courses
    visibility: Mapped[str] = mapped_column(String(20))
    # Hash of name + course + visibility: the versions of one file share it.
    scope_key: Mapped[str] = mapped_column(String(64))
    version: Mapped[int]
    checksum: Mapped[str] = mapped_column(String(64), index=True)
    status: Mapped[str] = mapped_column(String(20), index=True)
    object_key: Mapped[str] = mapped_column(String(255))
    uploaded_by: Mapped[str] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(Timestamp, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(Timestamp, default=utc_now, onupdate=utc_now)


class IngestionJob(Base):
    """Work waiting for the ingestion worker."""

    __tablename__ = "ingestion_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id"), index=True)
    status: Mapped[str] = mapped_column(String(20), index=True)
    attempts: Mapped[int] = mapped_column(default=0)
    error_code: Mapped[str | None] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(Timestamp, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(Timestamp, default=utc_now, onupdate=utc_now)
