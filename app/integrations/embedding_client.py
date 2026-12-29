import httpx

from app.core.config import settings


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

        embeddings = data.get("embeddings", [])

        if not embeddings:
            raise RuntimeError("Embedding service returned no embeddings.")

        vector: list[float] = [float(value) for value in embeddings[0]]

        if len(vector) != self.dimensions:
            raise ValueError(f"Expected {self.dimensions} dimensions, received {len(vector)}.")

        return vector
