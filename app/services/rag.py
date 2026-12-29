from typing import Protocol
from uuid import UUID

from pydantic import BaseModel

from app.core.errors import ApiError
from app.core.security import Principal
from app.schemas.ask import Source


class RagAnswer(BaseModel):
    answer: str
    sources: list[Source]
    grounded: bool
    session_id: UUID | None = None


class RagService(Protocol):
    def answer(
        self,
        question: str,
        principal: Principal,
        course_id: UUID | None = None,
        session_id: UUID | None = None,
    ) -> RagAnswer: ...


def get_rag_service() -> RagService:
    raise ApiError(503, "ASSISTANT_UNAVAILABLE", "The assistant is not available yet")
