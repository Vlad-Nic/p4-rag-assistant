"""Test RAG orchestration without infrastructure or an LLM."""

import json
import unittest
from unittest.mock import AsyncMock

from app.services.rag import SYSTEM_PROMPT, ModelUnavailable, RagService
from app.services.rag_contracts import RetrievedChunk


class RagServiceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.principal = object()
        self.chunk = RetrievedChunk("chunk-1", "guide.pdf", "Java basics are required.", 4)
        self.retriever = AsyncMock()
        self.retriever.retrieve.return_value = [self.chunk]
        self.model = AsyncMock()
        self.model.generate.return_value = "Java basics are required. [chunk-1]"
        self.service = RagService(self.retriever, self.model, top_k=5)

    async def test_question_scope_and_principal_pass_to_retriever(self):
        await self.service.draft(
            question="  What are the prerequisites?  ",
            principal=self.principal,
            course_id="course-1",
        )
        self.retriever.retrieve.assert_awaited_once_with(
            question="What are the prerequisites?",
            principal=self.principal,
            course_id="course-1",
            top_k=5,
        )

    async def test_only_question_and_evidence_go_to_model(self):
        result = await self.service.draft(question="What is required?", principal=self.principal)
        call = self.model.generate.await_args.kwargs
        self.assertEqual(call["system"], SYSTEM_PROMPT)
        self.assertEqual(
            json.loads(call["user"]),
            {
                "question": "What is required?",
                "evidence": [{"chunk_id": "chunk-1", "text": "Java basics are required."}],
            },
        )
        self.assertEqual(result.text, "Java basics are required. [chunk-1]")
        self.assertEqual(result.evidence, (self.chunk,))
        self.assertNotIn("Java basics", repr(result))

    async def test_no_evidence_skips_model(self):
        self.retriever.retrieve.return_value = []
        result = await self.service.draft(question="What is required?", principal=self.principal)
        self.assertIsNone(result.text)
        self.assertEqual(result.evidence, ())
        self.model.generate.assert_not_awaited()

    async def test_retrieval_denial_propagates_without_retry_or_generation(self):
        self.retriever.retrieve.side_effect = PermissionError("denied")
        with self.assertRaises(PermissionError):
            await self.service.draft(question="What is required?", principal=self.principal)
        self.retriever.retrieve.assert_awaited_once()
        self.model.generate.assert_not_awaited()

    async def test_model_error_propagates(self):
        self.model.generate.side_effect = ModelUnavailable("unavailable")
        with self.assertRaises(ModelUnavailable):
            await self.service.draft(question="What is required?", principal=self.principal)

    async def test_blank_model_output_rejected(self):
        self.model.generate.return_value = "  "
        with self.assertRaises(ModelUnavailable):
            await self.service.draft(question="What is required?", principal=self.principal)

    async def test_top_k_limit_is_respected_even_if_retriever_returns_more(self):
        other = RetrievedChunk("chunk-2", "guide.pdf", "Other evidence", 5)
        self.retriever.retrieve.return_value = [self.chunk, other]
        service = RagService(self.retriever, self.model, top_k=1)
        result = await service.draft(question="What is required?", principal=self.principal)
        self.assertEqual(result.evidence, (self.chunk,))
        data = json.loads(self.model.generate.await_args.kwargs["user"])
        self.assertEqual(len(data["evidence"]), 1)

    async def test_invalid_question_rejected_before_retrieval(self):
        for question in ("  ", "ab", "a" * 4001):
            with self.subTest(question=question[:10]), self.assertRaises(ValueError):
                await self.service.draft(question=question, principal=self.principal)
        self.retriever.retrieve.assert_not_awaited()

    def test_invalid_top_k(self):
        with self.assertRaises(ValueError):
            RagService(self.retriever, self.model, top_k=0)

    async def test_oversized_chunks_excluded_from_draft_evidence(self):
        too_large = RetrievedChunk("large", "guide.pdf", "x" * 4096)
        self.retriever.retrieve.return_value = [too_large, self.chunk]
        service = RagService(self.retriever, self.model, top_k=5, num_ctx=2048)
        with self.assertLogs("app.services.rag", level="INFO") as logs:
            result = await service.draft(question="What is required?", principal=self.principal)
        self.assertEqual(result.evidence, (self.chunk,))
        data = json.loads(self.model.generate.await_args.kwargs["user"])
        self.assertEqual([chunk["chunk_id"] for chunk in data["evidence"]], ["chunk-1"])
        self.assertIn("omitted 1 retrieved chunks", logs.output[0])
        self.assertNotIn(self.chunk.text, logs.output[0])

    async def test_no_fitting_evidence_skips_model(self):
        self.retriever.retrieve.return_value = [RetrievedChunk("large", "guide.pdf", "x" * 4096)]
        service = RagService(self.retriever, self.model, top_k=5, num_ctx=2048)
        result = await service.draft(question="What is required?", principal=self.principal)
        self.assertIsNone(result.text)
        self.assertEqual(result.evidence, ())
        self.model.generate.assert_not_awaited()

    def test_invalid_context_window(self):
        with self.assertRaisesRegex(ValueError, "context window"):
            RagService(self.retriever, self.model, top_k=5, num_ctx=1024)
