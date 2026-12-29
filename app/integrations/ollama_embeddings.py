"""Ollama embedding provider for document indexing and query retrieval."""

import asyncio
from collections.abc import Sequence
from math import isfinite

from langchain_ollama import OllamaEmbeddings

from app.core.config import Settings

DOCUMENT_PREFIX = "search_document: "
QUERY_PREFIX = "search_query: "


class EmbeddingUnavailable(RuntimeError):
    """Raised when the embedding provider fails or returns invalid vectors."""


class OllamaEmbeddingModel:
    def __init__(self, settings: Settings) -> None:
        self.model_name = settings.embedding_model
        self.dimensions = settings.embedding_dimensions

        self._embeddings = OllamaEmbeddings(
            model=settings.embedding_model,
            base_url=settings.ollama_base_url,
        )

    async def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []

        if any(not text.strip() for text in texts):
            raise ValueError("Document text cannot be blank")

        prefixed_texts = [f"{DOCUMENT_PREFIX}{text}" for text in texts]

        try:
            async with asyncio.timeout(60):
                vectors = await self._embeddings.aembed_documents(prefixed_texts)
        except Exception:
            raise EmbeddingUnavailable("The local embedding model is unavailable") from None

        if len(vectors) != len(texts):
            raise EmbeddingUnavailable("Embedding count does not match document count")

        for vector in vectors:
            self._validate_vector(vector)

        return vectors

    async def embed_query(self, query: str) -> list[float]:
        if not query.strip():
            raise ValueError("Query cannot be blank")

        try:
            async with asyncio.timeout(60):
                vector = await self._embeddings.aembed_query(f"{QUERY_PREFIX}{query}")
        except Exception:
            raise EmbeddingUnavailable("The local embedding model is unavailable") from None

        self._validate_vector(vector)

        return vector

    def _validate_vector(self, vector: list[float]) -> None:
        if len(vector) != self.dimensions:
            raise EmbeddingUnavailable(f"Embedding must contain {self.dimensions} dimensions")

        if not all(isfinite(value) for value in vector):
            raise EmbeddingUnavailable("Embedding contains invalid numerical values")

        if not any(vector):
            raise EmbeddingUnavailable("Embedding cannot be a zero vector")
