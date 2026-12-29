"""Module 4 contract tests; runnable without provider credentials or a DB."""

import asyncio
import unittest
from dataclasses import FrozenInstanceError, asdict

from app.services.rag_contracts import AuthorizedRetriever, RetrievedChunk, SourceCitation


class RetrievedChunkTests(unittest.TestCase):
    def test_pdf_chunk_preserves_source_metadata(self):
        chunk = RetrievedChunk("guide-v1-p4-1", "guide.pdf", "Evidence", 4, "Setup")
        self.assertEqual(chunk.source_name, "guide.pdf")
        self.assertEqual(chunk.page, 4)
        self.assertEqual(chunk.section, "Setup")
        self.assertEqual(chunk.text, "Evidence")

    def test_non_paginated_source(self):
        chunk = RetrievedChunk("guide-v1-1", "guide.md", "Evidence", section="Setup")
        self.assertIsNone(chunk.page)

    def test_required_fields_reject_blank_text(self):
        for field in ("chunk_id", "source_name", "text"):
            with self.subTest(field=field):
                values = dict(chunk_id="id", source_name="guide.md", text="Evidence")
                values[field] = "  "
                with self.assertRaisesRegex(ValueError, field):
                    RetrievedChunk(**values)

    def test_invalid_page_numbers(self):
        for page in (0, -1, True, 1.5, "4"):
            with self.subTest(page=page), self.assertRaises(ValueError):
                RetrievedChunk("id", "guide.pdf", "Evidence", page=page)

    def test_blank_section_rejected(self):
        with self.assertRaisesRegex(ValueError, "section"):
            RetrievedChunk("id", "guide.md", "Evidence", section=" ")

    def test_chunk_is_immutable(self):
        chunk = RetrievedChunk("id", "guide.md", "Evidence")
        with self.assertRaises(FrozenInstanceError):
            chunk.text = "Changed"


class SourceCitationTests(unittest.TestCase):
    def test_citation_uses_retrieved_metadata_and_excludes_raw_text(self):
        chunk = RetrievedChunk("id", "guide.pdf", "Evidence", 4, "Setup")
        citation = SourceCitation.from_chunk(chunk)
        self.assertEqual(
            asdict(citation),
            {
                "document": "guide.pdf",
                "chunk_id": "id",
                "page": 4,
                "section": "Setup",
            },
        )

    def test_citation_supports_non_paginated_sources(self):
        citation = SourceCitation.from_chunk(RetrievedChunk("id", "guide.md", "Evidence"))
        self.assertIsNone(citation.page)
        self.assertIsNone(citation.section)


class RetrieverContractTests(unittest.TestCase):
    def test_async_retriever_accepts_trusted_principal_and_scope(self):
        # This fake checks the call shape only; it is not an ACL implementation.
        principal = object()
        chunk = RetrievedChunk("id", "guide.md", "Evidence")
        calls = []

        class FakeRetriever:
            async def retrieve(self, *, question, principal, course_id, top_k):
                calls.append((question, principal, course_id, top_k))
                return [chunk]

        retriever: AuthorizedRetriever[object] = FakeRetriever()
        result = asyncio.run(
            retriever.retrieve(
                question="What is RAG?",
                principal=principal,
                course_id="course-1",
                top_k=5,
            )
        )
        self.assertEqual(calls, [("What is RAG?", principal, "course-1", 5)])
        self.assertEqual(result, [chunk])


if __name__ == "__main__":
    unittest.main()
