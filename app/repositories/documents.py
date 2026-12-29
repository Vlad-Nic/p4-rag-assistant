from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session, aliased

from app.repositories.models import Document, DocumentStatus

# A copy in one of these states does not count: the same file may be uploaded again.
_NOT_USABLE = (DocumentStatus.REJECTED, DocumentStatus.FAILED, DocumentStatus.DELETED)


class DocumentRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, document_id: str) -> Document | None:
        return self.session.get(Document, document_id)

    def find_duplicate(
        self, checksum: str, course_id: str | None, visibility: str
    ) -> Document | None:
        """The same content for the same audience, if it is the newest version of its file."""
        newer = aliased(Document)
        has_newer = exists().where(
            newer.scope_key == Document.scope_key, newer.version > Document.version
        )
        return self.session.scalars(
            select(Document)
            .where(
                Document.checksum == checksum,
                Document.course_id.is_(None)
                if course_id is None
                else Document.course_id == course_id,
                Document.visibility == visibility,
                Document.status.not_in(_NOT_USABLE),
                ~has_newer,
            )
            .limit(1)
        ).first()

    def next_version(self, scope_key: str) -> int:
        latest = self.session.scalar(
            select(func.max(Document.version)).where(Document.scope_key == scope_key)
        )
        return (latest or 0) + 1
