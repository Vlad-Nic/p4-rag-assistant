"""Verify citation checking is wired to the actual prompt evidence."""

import unittest
from unittest.mock import AsyncMock

from app.services.citations import INSUFFICIENT_EVIDENCE, CitationStatus
from app.services.rag import ModelUnavailable, RagService
from app.services.rag_contracts import RetrievedChunk


class CitedRagTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.principal = object()
        self.chunk = RetrievedChunk("chunk-1", "guide.pdf", "Java basics are required.", 4)
        self.retriever = AsyncMock()
        self.retriever.retrieve.return_value = [self.chunk]
        self.model = AsyncMock()
        self.model.generate.return_value = "Java basics are required. [chunk-1]"
        self.service = RagService(self.retriever, self.model, top_k=5)

    async def test_validated_draft_contains_resolved_sources(self):
        result = await self.service.cited_draft(
            question="What is required?", principal=self.principal, course_id="course-1"
        )
        self.assertTrue(result.citations_valid)
        self.assertEqual(result.sources[0].document, "guide.pdf")
        self.assertEqual(result.sources[0].page, 4)
        self.retriever.retrieve.assert_awaited_once_with(
            question="What is required?", principal=self.principal, course_id="course-1", top_k=5
        )

    async def test_excluded_chunk_id_cannot_be_cited(self):
        excluded = RetrievedChunk("excluded", "private.pdf", "x" * 4096)
        self.retriever.retrieve.return_value = [excluded, self.chunk]
        self.model.generate.return_value = "Unverified text [excluded]"
        service = RagService(self.retriever, self.model, top_k=5, num_ctx=2048)
        result = await service.cited_draft(question="What is required?", principal=self.principal)
        self.assertEqual(result.status, CitationStatus.INVALID)
        self.assertIsNone(result.text)
        self.assertEqual(result.sources, ())

    async def test_unknown_citations_are_discarded_and_logs_are_safe(self):
        self.model.generate.return_value = "Sensitive fabricated answer [unknown]"
        with self.assertLogs("app.services.rag", level="INFO") as logs:
            result = await self.service.cited_draft(
                question="What is required?", principal=self.principal
            )
        self.assertEqual(result.status, CitationStatus.INVALID)
        self.assertIsNone(result.text)
        self.assertIn("status=invalid", logs.output[0])
        self.assertNotIn("Sensitive", logs.output[0])

    async def test_no_evidence_skips_generation_and_returns_no_sources(self):
        self.retriever.retrieve.return_value = []
        result = await self.service.cited_draft(
            question="What is required?", principal=self.principal
        )
        self.assertEqual(result.status, CitationStatus.NO_EVIDENCE)
        self.assertEqual(result.sources, ())
        self.model.generate.assert_not_awaited()

    async def test_explicit_abstention_is_not_citation_valid(self):
        self.model.generate.return_value = INSUFFICIENT_EVIDENCE
        result = await self.service.cited_draft(
            question="What is required?", principal=self.principal
        )
        self.assertEqual(result.status, CitationStatus.ABSTAINED)
        self.assertIsNone(result.text)

    async def test_provider_failure_not_converted_to_invalid_citation(self):
        self.model.generate.side_effect = ModelUnavailable("unavailable")
        with self.assertRaises(ModelUnavailable):
            await self.service.cited_draft(question="What is required?", principal=self.principal)
