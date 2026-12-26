"""Settings-driven database access shared by the API and the Temporal worker."""
from functools import lru_cache

from app.config.settings import get_settings
from app.db.session import Database, open_database
from app.repositories.document_repository import DocumentRepository


@lru_cache
def get_database() -> Database:
    """Return a process-wide cached Database built from settings."""
    return open_database(get_settings().database_url)


def get_document_repository() -> DocumentRepository:
    """Return a DocumentRepository bound to the shared session factory."""
    return DocumentRepository(get_database().sessions)
