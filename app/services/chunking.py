from collections.abc import Sequence
from dataclasses import dataclass
from typing import TypedDict
from uuid import NAMESPACE_URL, uuid5

from langchain_text_splitters import RecursiveCharacterTextSplitter


class ExtractedSection(TypedDict):
    page: int | None
    section: str | None
    text: str


@dataclass(frozen=True)
class DocumentMetadata:
    document_id: str
    version: int
    source_name: str
    course_id: str | None
    visibility: str


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    point_id: str
    document_id: str
    version: int
    source_name: str
    page: int | None
    section: str | None
    ordinal: int
    course_id: str | None
    visibility: str
    text: str
    start_index: int
    end_index: int


class ChunkingService:
    def __init__(self, chunk_size: int, chunk_overlap: int) -> None:
        if chunk_size <= 0:
            raise ValueError("Chunk size must be positive")

        if not 0 <= chunk_overlap < chunk_size:
            raise ValueError("Chunk overlap must be smaller than chunk size")

        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            length_function=len,
            add_start_index=True,
        )

    def chunk_document(
        self,
        document: DocumentMetadata,
        sections: Sequence[ExtractedSection],
    ) -> list[Chunk]:
        chunks: list[Chunk] = []

        for part in sections:
            if not part["text"].strip():
                continue

            for piece in self.splitter.create_documents([part["text"]]):
                text = piece.page_content
                start_index = piece.metadata.get("start_index")

                if not isinstance(start_index, int) or start_index < 0:
                    raise ValueError("Cannot locate chunk in extracted text")

                end_index = start_index + len(text)

                if part["text"][start_index:end_index] != text:
                    raise ValueError("Chunk offsets do not match extracted text")
                ordinal = len(chunks)

                chunk_id = f"{document.document_id}:v{document.version}:c{ordinal:05d}"

                point_id = str(uuid5(NAMESPACE_URL, f"p4:lms_chunks:{chunk_id}"))

                chunks.append(
                    Chunk(
                        chunk_id=chunk_id,
                        point_id=point_id,
                        document_id=document.document_id,
                        version=document.version,
                        source_name=document.source_name,
                        page=part["page"],
                        section=part["section"],
                        ordinal=ordinal,
                        course_id=document.course_id,
                        visibility=document.visibility,
                        text=text,
                        start_index=start_index,
                        end_index=end_index,
                    )
                )

        return chunks
