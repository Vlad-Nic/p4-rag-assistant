from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.schemas.retrieval import AuthenticatedPrincipal
from app.services.retrieval_service import RetrievalService


@pytest.mark.asyncio
async def test_retrieve_returns_ranked_chunks():
    embedding_client = SimpleNamespace(
        embed_query=AsyncMock(return_value=[0.1] * 768)
    )

    point = SimpleNamespace(
        id="point-1",
        score=0.92,
        payload={
            "chunk_id": "chunk-1",
            "document_id": "document-1",
            "source_name": "Java Guide.pdf",
            "text": "Java supports object-oriented programming.",
            "page": 4,
            "section": "Introduction",
            "ordinal": 0,
            "course_id": "course-1",
            "visibility": "course",
            "version": 1,
        },
    )

    vector_repository = SimpleNamespace(
        search=AsyncMock(return_value=[point])
    )

    service = RetrievalService(
        embedding_client=embedding_client,
        vector_repository=vector_repository,
    )

    principal = AuthenticatedPrincipal(
        subject="learner-1",
        role="LEARNER",
        allowed_course_ids=["course-1"],
        allowed_visibilities=["course"],
    )

    result = await service.retrieve(
        question="What is Java?",
        principal=principal,
        top_k=5,
    )

    assert result.total_results == 1
    assert result.results[0].chunk_id == "chunk-1"
    assert result.results[0].score == 0.92

    embedding_client.embed_query.assert_awaited_once_with(
        "What is Java?"
    )

    vector_repository.search.assert_awaited_once()


@pytest.mark.asyncio
async def test_retrieve_rejects_empty_question():
    service = RetrievalService(
        embedding_client=SimpleNamespace(
            embed_query=AsyncMock()
        ),
        vector_repository=SimpleNamespace(
            search=AsyncMock()
        ),
    )

    principal = AuthenticatedPrincipal(
        subject="learner-1",
        role="LEARNER",
        allowed_course_ids=["course-1"],
        allowed_visibilities=["course"],
    )

    with pytest.raises(ValueError):
        await service.retrieve("", principal)

    service.embedding_client.embed_query.assert_not_awaited()