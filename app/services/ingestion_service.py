"""PDF ingestion: pure processing stages + an IngestionService facade.

The module-level stage functions (parse/chunk/index) are path-based and pure,
so Temporal activities wrap them directly while bulky content spills to jsonl on
disk. `IngestionService` is the higher-level facade the API controller uses for
upload + synchronous ingest, reusing the same stages.
"""
import hashlib
from collections.abc import Callable
from pathlib import Path

from app.config.settings import get_settings
from app.db.provider import get_document_repository
from app.parser.pdf_parser import PdfParser
from app.repositories.document_repository import DuplicateDocumentError
from app.repositories.vector_store_repository import VectorStoreRepository
from app.schemas.document import Document, DocumentStatus
from app.services.chunking_service import chunk_text
from app.utils.jsonl import count_jsonl_lines, read_jsonl_batch, spill_path, write_jsonl


# --------------------------------------------------------------------------- #
# Stage 1 — parse the PDF into section records on disk
# --------------------------------------------------------------------------- #
def parse_pdf_to_jsonl(storage_path: str, filename: str) -> dict:
    parser = PdfParser.from_settings(get_settings())
    parsed = parser.parse(Path(storage_path))
    records = [{"title": s.title, "content": s.content} for s in parsed.sections]
    out = spill_path(Path(storage_path), filename, "parsed")
    write_jsonl(out, records)
    return {"parsed_path": str(out), "sections": len(records)}


# --------------------------------------------------------------------------- #
# Stage 2 — chunk each section into embedding-sized records on disk
# --------------------------------------------------------------------------- #
def chunk_sections_to_jsonl(
    parsed_path: str, filename: str, document_id: str, source: str
) -> dict:
    parsed = Path(parsed_path)
    sections = read_jsonl_batch(parsed, 0, count_jsonl_lines(parsed))

    chunk_records: list[dict] = []
    for section in sections:
        for text in chunk_text(section["content"]):
            chunk_records.append(
                {
                    "text": text,
                    "title": section.get("title", ""),
                    "document_id": document_id,
                    "source": source,
                }
            )

    # parsed lives in uploads/<sha>/staging/, so parent.parent is the upload dir.
    upload_path = parsed.parent.parent / Path(filename).name
    out = spill_path(upload_path, filename, "chunks")
    write_jsonl(out, chunk_records)
    return {"chunks_path": str(out), "chunks_count": len(chunk_records)}


# --------------------------------------------------------------------------- #
# Stage 3 — embed + upsert one batch of chunks into Qdrant
# --------------------------------------------------------------------------- #
def index_chunk_batch(chunks_path: str, offset: int, batch_size: int) -> int:
    batch = read_jsonl_batch(Path(chunks_path), offset, batch_size)
    if not batch:
        return 0
    return VectorStoreRepository().add_chunks(batch)


# --------------------------------------------------------------------------- #
# Facade used by the API controller
# --------------------------------------------------------------------------- #
class IngestionService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.documents = get_document_repository()
        self.vector_store = VectorStoreRepository()

    def save_upload(self, filename: str, content: bytes) -> Document:
        """Persist an uploaded PDF and create its Postgres record (dedup by hash)."""
        digest = hashlib.sha256(content).hexdigest()
        if self.documents.get_by_content_hash(digest) is not None:
            raise DuplicateDocumentError(digest)

        safe_name = Path(filename).name
        dest_dir = Path(self.settings.upload_dir) / digest
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / safe_name
        dest.write_bytes(content)

        return self.documents.create(
            filename=safe_name,
            storage_path=str(dest),
            content_sha256=digest,
            byte_size=len(content),
        )

    def ingest_document_sync(
        self,
        document: Document,
        *,
        index_batch_size: int | None = None,
        on_index_batch: Callable[[int, int], None] | None = None,
    ) -> dict:
        """Run parse -> chunk -> index inline, driving the Postgres status.

        `on_index_batch(indexed_so_far, total)` is invoked after each batch so
        callers (e.g. a progress bar or a Temporal heartbeat) can observe it.
        """
        self.documents.update_status(document.id, DocumentStatus.PROCESSING)
        try:
            parsed = parse_pdf_to_jsonl(document.storage_path, document.filename)
            chunked = chunk_sections_to_jsonl(
                parsed["parsed_path"],
                document.filename,
                str(document.id),
                document.filename,
            )
            total = chunked["chunks_count"]
            batch_size = index_batch_size or self.settings.index_batch_size

            indexed = 0
            for start in range(0, total, batch_size):
                indexed += index_chunk_batch(chunked["chunks_path"], start, batch_size)
                if on_index_batch:
                    on_index_batch(indexed, total)

            self.documents.update_status(
                document.id, DocumentStatus.READY, chunk_count=indexed
            )
            return {
                "document_id": str(document.id),
                "filename": document.filename,
                "chunks_created": indexed,
            }
        except Exception as exc:
            self.documents.update_status(
                document.id, DocumentStatus.FAILED, error_message=str(exc)[:1000]
            )
            raise
