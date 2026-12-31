"""FastAPI dependency providers for settings, DB, repositories, and services."""
from functools import lru_cache

from app.config.settings import Settings
from app.db.session import Database, open_database
from app.repositories.document_repository import DocumentRepository
from app.repositories.vector_repository import VectorRepository
from app.services.document_service import DocumentService


@lru_cache
def get_settings() -> Settings:
    """Process-wide cached settings."""
    return Settings()


@lru_cache
def get_database() -> Database:
    """Process-wide cached Database (one engine + session factory)."""
    return open_database(get_settings().database_url)


@lru_cache
def get_vector_repository() -> VectorRepository:
    """Cached vector repo (reuses the embedding model + Qdrant client)."""
    return VectorRepository.from_settings(get_settings())


def get_document_repository() -> DocumentRepository:
    return DocumentRepository(get_database().sessions)


def get_document_service() -> DocumentService:
    return DocumentService(
        settings=get_settings(),
        documents=get_document_repository(),
        vectors=get_vector_repository(),
    )
