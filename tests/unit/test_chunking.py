from dataclasses import replace
from uuid import UUID

import pytest

from app.services.chunking import ChunkingService, DocumentMetadata


def test_preserves_document_metadata():
    service = ChunkingService(chunk_size=900, chunk_overlap=150)

    document = DocumentMetadata(
        document_id="123",
        version=1,
        source_name="java-guide.pdf",
        course_id=None,
        visibility="course",
    )

    chunks = service.chunk_document(
        document,
        [
            {
                "page": 1,
                "section": "Introduction",
                "text": "Java is an object-oriented language.",
            }
        ],
    )

    assert len(chunks) == 1
    assert chunks[0].document_id == "123"
    assert chunks[0].version == 1
    assert chunks[0].source_name == "java-guide.pdf"
    assert chunks[0].page == 1
    assert chunks[0].section == "Introduction"
    assert chunks[0].ordinal == 0
    assert chunks[0].course_id is None
    assert chunks[0].visibility == "course"
    assert chunks[0].text == "Java is an object-oriented language."


def test_chunk_size_overlap_and_offsets():
    service = ChunkingService(chunk_size=6, chunk_overlap=2)

    document = DocumentMetadata(
        document_id="123",
        version=1,
        source_name="test.txt",
        course_id=None,
        visibility="course",
    )

    chunks = service.chunk_document(
        document,
        [{"page": 1, "section": None, "text": "ABCDEFGHIJ"}],
    )

    assert len(chunks) == 2
    assert chunks[0].text == "ABCDEF"
    assert chunks[1].text == "EFGHIJ"

    assert chunks[0].start_index == 0
    assert chunks[0].end_index == 6
    assert chunks[1].start_index == 4
    assert chunks[1].end_index == 10


def test_skips_empty_text():
    service = ChunkingService(chunk_size=900, chunk_overlap=150)

    document = DocumentMetadata(
        document_id="123",
        version=1,
        source_name="empty.pdf",
        course_id=None,
        visibility="course",
    )

    chunks = service.chunk_document(
        document,
        [
            {"page": 1, "section": None, "text": ""},
            {"page": 2, "section": None, "text": "   "},
        ],
    )

    assert chunks == []


def test_chunk_ids_are_deterministic():
    service = ChunkingService(chunk_size=900, chunk_overlap=150)

    document = DocumentMetadata(
        document_id="00000000-0000-4000-8000-000000000001",
        version=1,
        source_name="java-guide.pdf",
        course_id=None,
        visibility="course",
    )

    sections = [
        {
            "page": 1,
            "section": "Introduction",
            "text": "Java basics",
        }
    ]

    first = service.chunk_document(document, sections)
    second = service.chunk_document(document, sections)

    assert first[0].chunk_id == second[0].chunk_id
    assert first[0].point_id == second[0].point_id
    assert UUID(first[0].point_id).version == 5

    new_document = replace(
        document,
        document_id="00000000-0000-4000-8000-000000000002",
        version=2,
    )

    newer = service.chunk_document(new_document, sections)

    assert first[0].chunk_id != newer[0].chunk_id
    assert first[0].point_id != newer[0].point_id


def test_preserves_page_boundaries():
    service = ChunkingService(chunk_size=900, chunk_overlap=150)

    document = DocumentMetadata(
        document_id="123",
        version=1,
        source_name="java-guide.pdf",
        course_id=None,
        visibility="course",
    )

    chunks = service.chunk_document(
        document,
        [
            {"page": 1, "section": "Basics", "text": "Java basics"},
            {"page": 2, "section": "Classes", "text": "Java classes"},
        ],
    )

    assert len(chunks) == 2
    assert chunks[0].page == 1
    assert chunks[1].page == 2
    assert chunks[0].ordinal == 0
    assert chunks[1].ordinal == 1


@pytest.mark.parametrize(
    ("size", "overlap"),
    [(0, 0), (-1, 0), (900, -1), (900, 900), (900, 1000)],
)
def test_invalid_chunk_configuration(size: int, overlap: int):
    with pytest.raises(ValueError):
        ChunkingService(chunk_size=size, chunk_overlap=overlap)
