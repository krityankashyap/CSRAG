import re
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.repositories.document_model import DocumentRecord
from app.schemas.document import Document, DocumentStatus

_SHA256 = re.compile(r"^[0-9a-f]{64}$")


class DocumentNotFoundError(Exception):
    def __init__(self, document_id: UUID) -> None:
        self.document_id = document_id
        super().__init__(f"document {document_id} was not found")


class DuplicateDocumentError(Exception):
    def __init__(self, content_sha256: str) -> None:
        self.content_sha256 = content_sha256
        super().__init__(f"document already exists for content hash {content_sha256}")


class _Unset:
    """Sentinel type: distinguishes 'argument not passed' from an explicit None."""


# Default for optional update fields. `UNSET` means "leave this column alone";
# `None` means "write NULL to this column".
UNSET = _Unset()


class DocumentRepository:
    def __init__(self, sessions: sessionmaker[Session]) -> None:
        self._sessions = sessions

    def create(
        self,
        *,
        filename: str,
        storage_path: str,
        content_sha256: str,
        byte_size: int,
    ) -> Document:
        now = _utcnow()
        record = DocumentRecord(
            id=uuid4(),
            filename=_required_text(filename, "filename", max_length=512),
            storage_path=_required_text(storage_path, "storage_path"),
            content_sha256=_sha256(content_sha256),
            byte_size=_nonnegative(byte_size, "byte_size"),
            status=DocumentStatus.UPLOADED.value,
            chunk_count=None,
            error_message=None,
            created_at=now,
            updated_at=now,
        )
        try:
            with self._sessions.begin() as session:
                session.add(record)
        except IntegrityError as exc:
            if "documents_content_sha256_key" in str(exc.orig):
                raise DuplicateDocumentError(record.content_sha256) from exc
            raise
        return _to_document(record)

    def get(self, document_id: UUID) -> Document | None:
        with self._sessions() as session:
            record = session.get(DocumentRecord, document_id)
            if record is None:
                return None
            return _to_document(record)

    def get_by_content_hash(self, content_sha256: str) -> Document | None:
        digest = _sha256(content_sha256)
        with self._sessions() as session:
            record = session.scalar(
                select(DocumentRecord).where(DocumentRecord.content_sha256 == digest)
            )
            if record is None:
                return None
            return _to_document(record)

    def list(self) -> list[Document]:
        with self._sessions() as session:
            records = session.scalars(
                select(DocumentRecord).order_by(
                    DocumentRecord.created_at.desc(),
                    DocumentRecord.id.desc(),
                )
            )
            return [_to_document(record) for record in records]

    def update_status(
        self,
        document_id: UUID,
        status: DocumentStatus,
        *,
        chunk_count: int | None | _Unset = UNSET,
        error_message: str | None | _Unset = UNSET,
    ) -> Document:
        # Validate only when the caller actually provided a concrete value.
        if not isinstance(chunk_count, _Unset) and chunk_count is not None:
            _nonnegative(chunk_count, "chunk_count")
        with self._sessions.begin() as session:
            record = session.get(DocumentRecord, document_id)
            if record is None:
                raise DocumentNotFoundError(document_id)
            record.status = status.value
            record.updated_at = _utcnow()
            # UNSET => skip the column; a real value (incl. None) => write it.
            if not isinstance(chunk_count, _Unset):
                record.chunk_count = chunk_count
            if not isinstance(error_message, _Unset):
                record.error_message = error_message
            return _to_document(record)

    def delete(self, document_id: UUID) -> bool:
        with self._sessions.begin() as session:
            record = session.get(DocumentRecord, document_id)
            if record is None:
                return False
            session.delete(record)
            return True


def _to_document(record: DocumentRecord) -> Document:
    return Document(
        id=record.id,
        filename=record.filename,
        storage_path=record.storage_path,
        content_sha256=record.content_sha256,
        byte_size=record.byte_size,
        status=DocumentStatus(record.status),
        chunk_count=record.chunk_count,
        error_message=record.error_message,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _required_text(value: str, field: str, *, max_length: int | None = None) -> str:
    text = value.strip()
    if not text:
        raise ValueError(f"{field} is required")
    if max_length is not None and len(text) > max_length:
        raise ValueError(f"{field} must be {max_length} characters or fewer")
    return text


def _sha256(value: str) -> str:
    if _SHA256.fullmatch(value) is None:
        raise ValueError("content_sha256 must be 64 lowercase hex characters")
    return value


def _nonnegative(value: int, field: str) -> int:
    if value < 0:
        raise ValueError(f"{field} must be zero or greater")
    return value
