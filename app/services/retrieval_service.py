from app.core.config import settings
from app.integrations.embedding_client import EmbeddingClient
from app.repositories.vector_repository import VectorRepository
from app.schemas.retrieval import (
    AuthenticatedPrincipal,
    RetrievalResponse,
    RetrievedChunk,
)
from app.services.access_policy import build_access_filter


class RetrievalService:
    """Coordinates secure vector retrieval."""

    def __init__(
        self,
        embedding_client: EmbeddingClient | None = None,
        vector_repository: VectorRepository | None = None,
    ) -> None:
        self.embedding_client = embedding_client or EmbeddingClient()
        self.vector_repository = vector_repository or VectorRepository()

    async def retrieve(
        self,
        question: str,
        principal: AuthenticatedPrincipal,
        top_k: int | None = None,
        course_id: str | None = None,
    ) -> RetrievalResponse:
        if not question.strip():
            raise ValueError("Question cannot be empty.")

        result_limit = top_k if top_k is not None else settings.top_k

        if result_limit < 1 or result_limit > settings.max_top_k:
            raise ValueError(f"top_k must be between 1 and {settings.max_top_k}.")

        # 1. Build the mandatory authorization filter.
        access_filter = build_access_filter(
            principal,
            course_id=course_id,
        )

        # 2. Convert the question into a vector.
        query_vector = await self.embedding_client.embed_query(question)

        # 3. Search Qdrant using the authorization filter.
        points = await self.vector_repository.search(
            query_vector=query_vector,
            query_filter=access_filter,
            limit=result_limit,
            score_threshold=settings.similarity_threshold,
        )

        # 4. Convert Qdrant points into M4-friendly results.
        chunks = []

        for point in points:
            payload = point.payload or {}

            chunks.append(
                RetrievedChunk(
                    chunk_id=str(payload.get("chunk_id", "")),
                    document_id=str(payload.get("document_id", "")),
                    source_name=str(payload.get("source_name", "")),
                    text=str(payload.get("text", "")),
                    score=float(point.score),
                    page=payload.get("page"),
                    section=payload.get("section"),
                    ordinal=payload.get("ordinal"),
                    course_id=payload.get("course_id"),
                    visibility=str(payload.get("visibility", "")),
                    version=payload.get("version"),
                )
            )

        return RetrievalResponse(
            question=question,
            results=chunks,
            total_results=len(chunks),
        )
