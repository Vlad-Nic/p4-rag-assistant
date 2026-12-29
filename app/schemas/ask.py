from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    question: Annotated[str, Field(min_length=3, max_length=4000)]
    session_id: UUID | None = None
    course_id: UUID | None = None


class Source(BaseModel):
    document: str
    chunk_id: str
    page: int | None = None
    section: str | None = None


class AskResponse(BaseModel):
    answer: str
    sources: list[Source]
    grounded: bool
    request_id: str
    session_id: UUID | None = None
