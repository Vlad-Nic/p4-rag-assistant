from qdrant_client import AsyncQdrantClient, models

from app.core.config import settings
from app.core.errors import ApiError


class VectorRepository:
    """Read-side repository for the LMS Qdrant collection."""

    def __init__(self) -> None:
        api_key = settings.qdrant_api_key.get_secret_value() if settings.qdrant_api_key else None

        self.client = AsyncQdrantClient(
            url=settings.qdrant_url,
            api_key=api_key,
        )
        self.collection_name = settings.qdrant_collection

    async def search(
        self,
        query_vector: list[float],
        query_filter: models.Filter,
        limit: int,
        score_threshold: float | None = None,
    ) -> list[models.ScoredPoint]:
        try:
            response = await self.client.query_points(
                collection_name=self.collection_name,
                query=query_vector,
                query_filter=query_filter,
                limit=limit,
                score_threshold=score_threshold,
                with_payload=True,
                with_vectors=False,
            )
        except Exception as error:
            raise ApiError(
                status=503,
                code="VECTOR_STORE_UNAVAILABLE",
                message="The vector search service is currently unavailable.",
            ) from error

        return response.points

    async def close(self) -> None:
        await self.client.close()
