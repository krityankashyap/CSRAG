from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class DocumentStatus(StrEnum):
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


class Document(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID
    filename: str
    storage_path: str
    content_sha256: str
    byte_size: int
    status: DocumentStatus
    chunk_count: int | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime
