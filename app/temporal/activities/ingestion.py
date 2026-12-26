"""Temporal activities for PDF ingestion.

Activities are plain *synchronous* functions: parsing (docling), embedding
(torch) and DB writes are all blocking work, so they run in the worker's thread
pool rather than blocking the async event loop. The `*_from_jsonl` variants are
the scalable path — they pass file paths and spill bulky content to disk; the
in-memory variants are the simple path for small PDFs.
"""
from pathlib import Path
from uuid import UUID

from temporalio import activity

from app.config.settings import get_settings
from app.db.provider import get_document_repository
from app.parser.pdf_parser import PdfParser
from app.repositories.vector_store_repository import VectorStoreRepository
from app.schemas.document import DocumentStatus
from app.services.chunking_service import chunk_text
from app.services.ingestion_service import (
    chunk_sections_to_jsonl,
    index_chunk_batch,
    parse_pdf_to_jsonl,
)


# --------------------------------------------------------------------------- #
# JSONL pipeline (scalable path: paths in, paths/counts out)
# --------------------------------------------------------------------------- #
@activity.defn(name="parse_documents_to_jsonl_activity")
def parse_documents_to_jsonl_activity(storage_path: str, filename: str) -> dict:
    activity.logger.info("Parsing %s to jsonl", filename)
    result = parse_pdf_to_jsonl(storage_path, filename)
    activity.logger.info("Parsed %s sections from %s", result["sections"], filename)
    return result


@activity.defn(name="chunk_documents_from_jsonl_activity")
def chunk_documents_from_jsonl_activity(
    parsed_path: str, filename: str, document_id: str, source: str
) -> dict:
    activity.logger.info("Chunking %s from %s", filename, parsed_path)
    result = chunk_sections_to_jsonl(parsed_path, filename, document_id, source)
    activity.logger.info("Produced %s chunks for %s", result["chunks_count"], filename)
    return result


@activity.defn(name="index_documents_from_jsonl_activity")
def index_documents_from_jsonl_activity(
    chunks_path: str, offset: int, batch_size: int
) -> int:
    activity.heartbeat(f"indexing chunks offset={offset} size={batch_size}")
    indexed = index_chunk_batch(chunks_path, offset, batch_size)
    activity.logger.info("Indexed %s chunks at offset %s", indexed, offset)
    return indexed


# --------------------------------------------------------------------------- #
# In-memory variants (simple path for small PDFs: data in, data out)
# --------------------------------------------------------------------------- #
@activity.defn(name="parse_documents_activity")
def parse_documents_activity(storage_path: str, filename: str) -> list[dict]:
    parser = PdfParser.from_settings(get_settings())
    parsed = parser.parse(Path(storage_path))
    return [{"title": section.title, "content": section.content} for section in parsed.sections]


@activity.defn(name="chunk_documents_activity")
def chunk_documents_activity(
    sections: list[dict], document_id: str, source: str
) -> list[dict]:
    chunks: list[dict] = []
    for section in sections:
        for text in chunk_text(section["content"]):
            chunks.append(
                {
                    "text": text,
                    "title": section.get("title", ""),
                    "document_id": document_id,
                    "source": source,
                }
            )
    return chunks


@activity.defn(name="index_documents_activity")
def index_documents_activity(chunks: list[dict]) -> int:
    if not chunks:
        return 0
    return VectorStoreRepository().add_chunks(chunks)


# --------------------------------------------------------------------------- #
# Document status lifecycle (Postgres) — called by the workflow around the run
# --------------------------------------------------------------------------- #
@activity.defn(name="mark_document_processing_activity")
def mark_document_processing_activity(document_id: str) -> None:
    get_document_repository().update_status(UUID(document_id), DocumentStatus.PROCESSING)


@activity.defn(name="mark_document_ready_activity")
def mark_document_ready_activity(document_id: str, chunk_count: int) -> None:
    get_document_repository().update_status(
        UUID(document_id), DocumentStatus.READY, chunk_count=chunk_count
    )


@activity.defn(name="mark_document_failed_activity")
def mark_document_failed_activity(document_id: str, error_message: str) -> None:
    get_document_repository().update_status(
        UUID(document_id), DocumentStatus.FAILED, error_message=error_message[:1000]
    )
