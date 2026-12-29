"""Deterministic citation validation using only selected authorized chunks."""

import unittest
from dataclasses import asdict

from app.services.citations import INSUFFICIENT_EVIDENCE, CitationStatus, validate_citations
from app.services.rag_contracts import RetrievedChunk


class CitationTests(unittest.TestCase):
    def setUp(self):
        self.first = RetrievedChunk("chunk-a", "guide.pdf", "Java prerequisites", 4, "Setup")
        self.second = RetrievedChunk("chunk-b", "policy.md", "Training policy", section="Policy")
        self.evidence = (self.first, self.second)

    def test_valid_citation_resolves_server_side_metadata(self):
        result = validate_citations("Java prerequisites. [chunk-a]", self.evidence)
        self.assertTrue(result.citations_valid)
        self.assertEqual(result.status, CitationStatus.VALID)
        self.assertEqual(result.text, "Java prerequisites. [chunk-a]")
        self.assertEqual(
            asdict(result.sources[0]),
            {"document": "guide.pdf", "chunk_id": "chunk-a", "page": 4, "section": "Setup"},
        )
        self.assertNotIn("Java prerequisites", repr(result))

    def test_only_cited_chunks_are_returned_in_first_citation_order(self):
        result = validate_citations(
            "Training policy [chunk-b].\nJava prerequisites [chunk-a] [chunk-b]",
            self.evidence,
        )
        self.assertTrue(result.citations_valid)
        self.assertEqual([source.chunk_id for source in result.sources], ["chunk-b", "chunk-a"])
        self.assertIsNone(result.sources[0].page)

    def test_invalid_reference_rejects_entire_answer(self):
        result = validate_citations(
            "Valid claim [chunk-a]\nFabricated claim [not-retrieved]", self.evidence
        )
        self.assertEqual(result.status, CitationStatus.INVALID)
        self.assertFalse(result.citations_valid)
        self.assertIsNone(result.text)
        self.assertEqual(result.sources, ())

    def test_missing_or_malformed_citations_rejected(self):
        for text in (
            "No citation",
            "Valid line [chunk-a]\nUncited line",
            "Claim [chunk-a",
            "Claim [[chunk-a]]",
            "Claim [] [chunk-a]",
            "Claim [chunk-a] extra text",
            "Claim [CHUNK-A]",
            "Claim [chunk-a](https://example.invalid)",
            "[chunk-a]",
            "[chunk-a] [chunk-b]",
            "Claim [chunk-a] [ chunk-b ]",
        ):
            with self.subTest(text=text):
                result = validate_citations(text, self.evidence)
                self.assertEqual(result.status, CitationStatus.INVALID)
                self.assertIsNone(result.text)
                self.assertEqual(result.sources, ())

    def test_no_evidence_has_distinct_status(self):
        result = validate_citations(None, ())
        self.assertEqual(result.status, CitationStatus.NO_EVIDENCE)
        self.assertIsNone(result.text)
        self.assertEqual(result.sources, ())

    def test_model_abstention_does_not_expose_sources(self):
        result = validate_citations(INSUFFICIENT_EVIDENCE, self.evidence)
        self.assertEqual(result.status, CitationStatus.ABSTAINED)
        self.assertIsNone(result.text)
        self.assertEqual(result.sources, ())

    def test_blank_draft_with_evidence_rejected(self):
        for text in (None, "", "  "):
            with self.subTest(text=text):
                result = validate_citations(text, self.evidence)
                self.assertEqual(result.status, CitationStatus.INVALID)

    def test_duplicate_evidence_id_fails_closed(self):
        conflict = RetrievedChunk("chunk-a", "other.pdf", "Different text")
        result = validate_citations("Claim [chunk-a]", (self.first, conflict))
        self.assertEqual(result.status, CitationStatus.INVALID)
        self.assertEqual(result.sources, ())

    def test_blank_lines_are_allowed_and_duplicate_citations_resolved_once(self):
        result = validate_citations(
            "First claim [chunk-a]\n\nSecond claim [chunk-a]", self.evidence
        )
        self.assertTrue(result.citations_valid)
        self.assertEqual(len(result.sources), 1)
