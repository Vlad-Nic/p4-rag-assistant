from pydantic import BaseModel, Field


class AuthenticatedPrincipal(BaseModel):
    """
    Trusted user information supplied by the authentication/API layer.

    These values must come from the validated JWT and P3 authorization
    lookup, not from the user's search request.
    """

    subject: str
    role: str
    allowed_course_ids: list[str] = Field(default_factory=list)
    allowed_visibilities: list[str] = Field(default_factory=list)
    tenant_id: str | None = None


class RetrievedChunk(BaseModel):
    """A chunk retrieved from Qdrant."""

    chunk_id: str
    document_id: str
    source_name: str
    text: str

    score: float
    page: int | None = None
    section: str | None = None
    ordinal: int | None = None

    course_id: str | None = None
    visibility: str
    version: int | str | None = None


class RetrievalResponse(BaseModel):
    """The ranked chunks returned by the retrieval service."""

    question: str
    results: list[RetrievedChunk]
    total_results: int
