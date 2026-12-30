"""Unit tests for the Ollama embedding integration."""

import unittest
from unittest.mock import AsyncMock, patch

from app.core.config import Settings
from app.integrations.ollama_embeddings import (
    EmbeddingUnavailable,
    OllamaEmbeddingModel,
)


class OllamaEmbeddingTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.settings = Settings(
            _env_file=None,
            embedding_model="nomic-embed-text",
            ollama_base_url="http://localhost:11434",
            embedding_dimensions=768,
        )

        patcher = patch("app.integrations.ollama_embeddings.OllamaEmbeddings")

        self.factory = patcher.start()
        self.addCleanup(patcher.stop)

        self.provider = self.factory.return_value
        self.provider.aembed_documents = AsyncMock()
        self.provider.aembed_query = AsyncMock()

        self.model = OllamaEmbeddingModel(self.settings)

    async def test_uses_configured_model(self) -> None:
        self.factory.assert_called_once_with(
            model="nomic-embed-text",
            base_url="http://localhost:11434",
        )

    async def test_uses_configured_embedding_dimensions(self) -> None:
        settings = self.settings.model_copy(update={"embedding_dimensions": 3})

        model = OllamaEmbeddingModel(settings)

        self.provider.aembed_query.return_value = [0.1, 0.2, 0.3]

        result = await model.embed_query("Test question")

        self.assertEqual(result, [0.1, 0.2, 0.3])
        self.assertEqual(model.dimensions, 3)

    async def test_document_embeddings_use_prefix(self) -> None:
        first_vector = [0.1] * 768
        second_vector = [0.2] * 768

        self.provider.aembed_documents.return_value = [
            first_vector,
            second_vector,
        ]

        result = await self.model.embed_documents(["Java basics", "Python basics"])

        self.assertEqual(result, [first_vector, second_vector])

        self.provider.aembed_documents.assert_awaited_once_with(
            [
                "search_document: Java basics",
                "search_document: Python basics",
            ]
        )

    async def test_query_embedding_uses_prefix(self) -> None:
        vector = [0.1] * 768
        self.provider.aembed_query.return_value = vector

        result = await self.model.embed_query("What is Java?")

        self.assertEqual(result, vector)

        self.provider.aembed_query.assert_awaited_once_with("search_query: What is Java?")

    async def test_empty_document_list(self) -> None:
        result = await self.model.embed_documents([])

        self.assertEqual(result, [])
        self.provider.aembed_documents.assert_not_awaited()

    async def test_blank_document_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            await self.model.embed_documents(["   "])

        self.provider.aembed_documents.assert_not_awaited()

    async def test_blank_query_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            await self.model.embed_query("   ")

        self.provider.aembed_query.assert_not_awaited()

    async def test_invalid_vector_dimensions(self) -> None:
        self.provider.aembed_query.return_value = [0.1] * 100

        with self.assertRaises(EmbeddingUnavailable):
            await self.model.embed_query("What is Java?")

    async def test_invalid_numeric_values(self) -> None:
        for value in (float("nan"), float("inf")):
            with self.subTest(value=value):
                self.provider.aembed_query.return_value = [value] * 768

                with self.assertRaises(EmbeddingUnavailable):
                    await self.model.embed_query("What is Java?")

    async def test_zero_vector_is_rejected(self) -> None:
        self.provider.aembed_query.return_value = [0.0] * 768

        with self.assertRaises(EmbeddingUnavailable):
            await self.model.embed_query("What is Java?")

    async def test_embedding_count_mismatch(self) -> None:
        self.provider.aembed_documents.return_value = [[0.1] * 768]

        with self.assertRaises(EmbeddingUnavailable):
            await self.model.embed_documents(["Java", "Python"])

    async def test_document_provider_failure(self) -> None:
        self.provider.aembed_documents.side_effect = RuntimeError("Sensitive provider information")

        with self.assertRaises(EmbeddingUnavailable) as error:
            await self.model.embed_documents(["Java"])

        self.assertNotIn("Sensitive", str(error.exception))

    async def test_query_provider_failure(self) -> None:
        self.provider.aembed_query.side_effect = RuntimeError("Sensitive provider information")

        with self.assertRaises(EmbeddingUnavailable) as error:
            await self.model.embed_query("What is Java?")

        self.assertNotIn("Sensitive", str(error.exception))
