from typing import Protocol
from uuid import UUID

from pydantic import BaseModel

from app.core.errors import ApiError
from app.core.security import Principal
from app.schemas.ask import Source


class AskResult(BaseModel):
    answer: str
    sources: list[Source]
    grounded: bool
    session_id: UUID | None = None


class AskService(Protocol):
    async def answer(
        self,
        question: str,
        principal: Principal,
        course_id: UUID | None = None,
        session_id: UUID | None = None,
    ) -> AskResult: ...


def get_ask_service() -> AskService:
    raise ApiError(503, "ASSISTANT_UNAVAILABLE", "The assistant is not available yet")
