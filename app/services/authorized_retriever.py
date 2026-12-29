from collections.abc import Sequence
from typing import Protocol, TypeVar

from app.schemas.retrieval import (
    AuthenticatedPrincipal,
    RetrievedChunk,
)
from app.services.retrieval_service import RetrievalService

PrincipalT = TypeVar("PrincipalT", contravariant=True)


class AuthorizedRetriever(Protocol[PrincipalT]):
    async def retrieve(
        self,
        *,
        question: str,
        principal: PrincipalT,
        course_id: str | None,
        top_k: int,
    ) -> Sequence[RetrievedChunk]: ...


class M3AuthorizedRetriever:
    """
    Adapter implementing the M4 AuthorizedRetriever contract.

    M5 supplies the trusted principal.
    M3 handles authorization filtering and vector retrieval.
    """

    def __init__(self, retrieval_service: RetrievalService) -> None:
        self.retrieval_service = retrieval_service

    async def retrieve(
        self,
        *,
        question: str,
        principal: AuthenticatedPrincipal,
        course_id: str | None,
        top_k: int,
    ) -> Sequence[RetrievedChunk]:
        result = await self.retrieval_service.retrieve(
            question=question,
            principal=principal,
            course_id=course_id,
            top_k=top_k,
        )

        return result.results
