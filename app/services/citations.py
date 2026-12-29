"""Resolve citations strictly against the complete chunks supplied to the model."""

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import StrEnum

from app.services.rag_contracts import RetrievedChunk, SourceCitation

INSUFFICIENT_EVIDENCE = "The approved sources do not contain enough information to answer."

# Chunk IDs are opaque, case-sensitive tokens; spaces and brackets are not
# supported inside a citation marker. The index must use compatible IDs.
_MARKER = re.compile(r"\[([^\[\]\s]+)\]")
_TRAILING_MARKERS = re.compile(r"(?:\s*\[[^\[\]\s]+\])+\s*[.!?]?$")


class CitationStatus(StrEnum):
    VALID = "valid"
    NO_EVIDENCE = "no_evidence"
    ABSTAINED = "abstained"
    INVALID = "invalid"


@dataclass(frozen=True, slots=True)
class CitedDraft:
    """Internal citation-check result, not a semantic grounding verdict."""

    text: str | None = field(repr=False)
    sources: tuple[SourceCitation, ...] = field(repr=False)
    status: CitationStatus

    @property
    def citations_valid(self) -> bool:
        return self.status is CitationStatus.VALID


def _rejected(status: CitationStatus) -> CitedDraft:
    return CitedDraft(text=None, sources=(), status=status)


def validate_citations(text: str | None, evidence: Sequence[RetrievedChunk]) -> CitedDraft:
    """Validate inline citations and resolve source metadata server-side.

    Reject the complete candidate on missing, unknown or malformed markers.
    Each nonempty line must contain a claim ending in at least one marker.
    Return sources in order of first citation, not retrieval order.
    This validates citation provenance and format, not factual entailment.
    """
    if not evidence:
        return _rejected(CitationStatus.NO_EVIDENCE)
    if text is None or not text.strip():
        return _rejected(CitationStatus.INVALID)

    text = text.strip()
    if text == INSUFFICIENT_EVIDENCE:
        return _rejected(CitationStatus.ABSTAINED)

    by_id = {chunk.chunk_id: chunk for chunk in evidence}
    if len(by_id) != len(evidence):
        # A repeated ID violates the unique evidence identity contract.
        return _rejected(CitationStatus.INVALID)

    sources: dict[str, SourceCitation] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue

        suffix = _TRAILING_MARKERS.search(line)
        if suffix is None:
            return _rejected(CitationStatus.INVALID)

        # A line consisting only of citation markers is not an answer.
        claim = _MARKER.sub("", line[: suffix.start()]).strip()
        if not any(character.isalnum() for character in claim):
            return _rejected(CitationStatus.INVALID)

        # Reject malformed or nested markers and any other bracket groups
        # that could be confused with a source reference.
        remaining = _MARKER.sub("", line)
        if "[" in remaining or "]" in remaining:
            return _rejected(CitationStatus.INVALID)

        for chunk_id in _MARKER.findall(line):
            chunk = by_id.get(chunk_id)
            if chunk is None:
                return _rejected(CitationStatus.INVALID)
            if chunk_id not in sources:
                sources[chunk_id] = SourceCitation.from_chunk(chunk)

    if not sources:
        return _rejected(CitationStatus.INVALID)
    return CitedDraft(text=text, sources=tuple(sources.values()), status=CitationStatus.VALID)
