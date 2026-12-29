"""Proposed internal contracts for the Module 4 RAG pipeline.

The retriever must return only already-authorized, active-version chunks.
Authentication and policy enforcement are intentionally outside this module.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol, Self


def _require_text(value: str, field: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-blank string")


@dataclass(frozen=True, slots=True)
class RetrievedChunk:
    """Evidence returned by Module 3 in relevance order.

    Page numbers are one-based; non-paginated sources may use None.
    IDs must uniquely identify a chunk/version in the indexed corpus.
    """

    chunk_id: str
    source_name: str
    text: str
    page: int | None = None
    section: str | None = None

    def __post_init__(self) -> None:
        _require_text(self.chunk_id, "chunk_id")
        _require_text(self.source_name, "source_name")
        _require_text(self.text, "text")
        if self.page is not None and (
            isinstance(self.page, bool) or not isinstance(self.page, int) or self.page < 1
        ):
            raise ValueError("page must be a positive, one-based integer")
        if self.section is not None:
            _require_text(self.section, "section")


@dataclass(frozen=True, slots=True)
class SourceCitation:
    """Public citation metadata derived from retrieved evidence, not the LLM."""

    document: str
    chunk_id: str
    page: int | None = None
    section: str | None = None

    @classmethod
    def from_chunk(cls, chunk: RetrievedChunk) -> Self:
        return cls(
            document=chunk.source_name,
            chunk_id=chunk.chunk_id,
            page=chunk.page,
            section=chunk.section,
        )


class AuthorizedRetriever[PrincipalT](Protocol):
    """Async boundary between Module 4 and Module 3.

    principal comes from Module 5's verified authentication dependency.
    course_id is an optional request scope, never proof of access.
    Implementations must derive mandatory ACL filters using trusted policy
    data and apply them inside the search; authorization errors must not
    trigger an unfiltered retry. An empty sequence means no usable results.
    """

    async def retrieve(
        self,
        *,
        question: str,
        principal: PrincipalT,
        course_id: str | None,
        top_k: int,
    ) -> Sequence[RetrievedChunk]: ...
