import httpx

from app.core.config import settings
from app.core.errors import ApiError


class EmbeddingClient:
    """Creates query embeddings using Ollama."""

    def __init__(self) -> None:
        self.base_url = settings.ollama_base_url.rstrip("/")
        self.model = settings.embedding_model
        self.dimensions = settings.embedding_dimensions

    async def embed_query(self, question: str) -> list[float]:
        if not question.strip():
            raise ValueError("Question cannot be empty.")

        prefixed_question = f"search_query: {question}"

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    f"{self.base_url}/api/embed",
                    json={
                        "model": self.model,
                        "input": prefixed_question,
                    },
                )

                response.raise_for_status()
                data = response.json()

        except (httpx.HTTPError, ValueError) as error:
            raise ApiError(
                status=503,
                code="EMBEDDING_UNAVAILABLE",
                message="The embedding service is currently unavailable.",
            ) from error

        embeddings = data.get("embeddings", [])

        if not embeddings or not isinstance(embeddings[0], list):
            raise ApiError(
                status=502,
                code="INVALID_EMBEDDING_RESPONSE",
                message="The embedding service returned an invalid response.",
            )

        vector: list[float] = [float(value) for value in embeddings[0]]

        if len(vector) != self.dimensions:
            raise ApiError(
                status=502,
                code="INVALID_EMBEDDING_RESPONSE",
                message="The embedding service returned an invalid vector.",
            )

        return vector
