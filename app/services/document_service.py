"""Document ingestion and lifecycle service.

Orchestrates the low-level repositories into the user-facing operations the
documents router exposes: synchronous upload/ingest, list, get, and delete.
"""
import hashlib
from pathlib import Path
from uuid import UUID

from app.config.settings import Settings
from app.parser.pdf_parser import PdfParser
from app.parser.section_chunker import SectionChunker
from app.repositories.document_repository import DocumentRepository, DuplicateDocumentError
from app.repositories.vector_repository import VectorRepository
from app.schemas.document import Document, DocumentStatus


class DocumentService:
    def __init__(
        self,
        *,
        settings: Settings,
        documents: DocumentRepository,
        vectors: VectorRepository,
    ) -> None:
        self.settings = settings
        self.documents = documents
        self.vectors = vectors
        self.parser = PdfParser.from_settings(settings)
        self.chunker = SectionChunker.from_settings(settings)

    def ingest(self, filename: str, content: bytes) -> Document:
        """Persist a PDF, parse + chunk + embed it, and index its chunks.

        Synchronous: returns once the document is READY (or raises, having
        marked it FAILED). Dedupes by content hash.
        """
        digest = hashlib.sha256(content).hexdigest()
        if self.documents.get_by_content_hash(digest) is not None:
            raise DuplicateDocumentError(digest)

        safe_name = Path(filename).name
        dest_dir = Path(self.settings.csrag_upload_dir) / digest
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / safe_name
        dest.write_bytes(content)

        document = self.documents.create(
            filename=safe_name,
            storage_path=str(dest),
            content_sha256=digest,
            byte_size=len(content),
        )

        self.documents.update_status(document.id, DocumentStatus.PROCESSING)
        try:
            parsed = self.parser.parse(dest)
            chunks = []
            for section in parsed.sections:
                chunks.extend(
                    self.chunker._doc_creator(section.content, section.title, parsed.source)
                )
            self.vectors.upsert(document.id, chunks)
            return self.documents.update_status(
                document.id, DocumentStatus.READY, chunk_count=len(chunks)
            )
        except Exception as exc:
            self.documents.update_status(
                document.id, DocumentStatus.FAILED, error_message=str(exc)[:1000]
            )
            raise

    def list_documents(self) -> list[Document]:
        return self.documents.list()

    def get_document(self, document_id: UUID) -> Document | None:
        return self.documents.get(document_id)

    def delete_document(self, document_id: UUID) -> bool:
        """Remove a document's vector chunks and its record. False if unknown."""
        self.vectors.delete(document_id)
        return self.documents.delete(document_id)
