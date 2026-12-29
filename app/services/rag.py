"""Internal question-to-draft and citation validation pipeline."""

import logging
from dataclasses import dataclass, field
from typing import Protocol

from app.core.config import DEFAULT_LLM_NUM_CTX, MIN_LLM_NUM_CTX
from app.services.citations import CitationStatus, CitedDraft, validate_citations
from app.services.rag_context import SYSTEM_PROMPT, build_context
from app.services.rag_contracts import AuthorizedRetriever, RetrievedChunk

log = logging.getLogger(__name__)


class ModelUnavailable(Exception):
    """Generation failed; safe to map to a provider-unavailable response."""


class ChatModel(Protocol):
    async def generate(self, *, system: str, user: str) -> str: ...


@dataclass(frozen=True, slots=True)
class RagDraft:
    """Internal result awaiting citation and grounding checks."""

    text: str | None = field(repr=False)
    evidence: tuple[RetrievedChunk, ...] = field(repr=False)


class RagService[PrincipalT]:
    def __init__(
        self,
        retriever: AuthorizedRetriever[PrincipalT],
        model: ChatModel,
        *,
        top_k: int,
        num_ctx: int = DEFAULT_LLM_NUM_CTX,
    ) -> None:
        if top_k < 1:
            raise ValueError("top_k must be positive")
        if num_ctx < MIN_LLM_NUM_CTX:
            raise ValueError("num_ctx is below the minimum context window")
        self._num_ctx = num_ctx
        self._retriever = retriever
        self._model = model
        self._top_k = top_k

    async def draft(
        self,
        *,
        question: str,
        principal: PrincipalT,
        course_id: str | None = None,
    ) -> RagDraft:
        """Generate a candidate answer using only already-authorized evidence."""
        question = question.strip()
        if not 3 <= len(question) <= 4000:
            raise ValueError("question must contain 3 to 4000 characters")

        # The retriever owns ACL filtering and receives the verified principal.
        # Never retry with a less restrictive query.
        retrieved = await self._retriever.retrieve(
            question=question,
            principal=principal,
            course_id=course_id,
            top_k=self._top_k,
        )
        context = build_context(
            question=question, chunks=retrieved[: self._top_k], num_ctx=self._num_ctx
        )
        if context.omitted_count:
            log.info("RAG context omitted %d retrieved chunks", context.omitted_count)
        if not context.evidence:
            return RagDraft(text=None, evidence=())

        text = await self._model.generate(system=SYSTEM_PROMPT, user=context.user_message)
        text = text.strip()
        if not text:
            raise ModelUnavailable("Model returned no answer")
        return RagDraft(text=text, evidence=context.evidence)


    async def cited_draft(
        self,
        *,
        question: str,
        principal: PrincipalT,
        course_id: str | None = None,
    ) -> CitedDraft:
        """Return only a citation-validated draft, without exposing rejected model text."""
        draft = await self.draft(question=question, principal=principal, course_id=course_id)
        result = validate_citations(draft.text, draft.evidence)
        if result.status is not CitationStatus.VALID:
            log.info("RAG citation check: status=%s", result.status.value)
        return result
