from functools import lru_cache

from pydantic import field_validator, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Process configuration loaded once from the environment."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
        populate_by_name=True
    )

    app_name: str = "scrag"
    environment: str = "local"
    log_level: str = "INFO"
    database_url: str
    qdrant_url: str = "http://localhost:6333"

    csrag_max_page_size: int = Field(default= 500, alias="CSRAG_PDF_MAX_PAGE")
    csrag_max_pdf_size_mb: int = Field(default= 50, alias="CSRAG_PDF_MAX_SIZE_MB")
    pdf_do_ocr: bool = Field(default= False, alias="CSRAG_PDF_DO_OCR")

    # Vector store / embeddings
    qdrant_collection: str = Field(default="csrag_documents", alias="QDRANT_COLLECTION")
    embedding_model: str = Field(default="BAAI/bge-small-en-v1.5", alias="EMBEDDING_MODEL")
    chunk_size: int = Field(default=512, alias="CSRAG_CHUNK_SIZE")

    # Ingestion
    upload_dir: str = Field(default="uploads", alias="UPLOAD_DIR")
    max_files_per_upload: int = Field(default=10, alias="MAX_FILES_PER_UPLOAD")
    index_batch_size: int = Field(default=100, alias="INDEX_BATCH_SIZE")
    use_temporal_ingestion: bool = Field(default=False, alias="USE_TEMPORAL_INGESTION")

    # Temporal
    temporal_host: str = Field(default="localhost:7233", alias="TEMPORAL_ADDRESS")
    temporal_namespace: str = Field(default="default", alias="TEMPORAL_NAMESPACE")
    temporal_task_queue: str = Field(default="csrag-ingestion", alias="TEMPORAL_TASK_QUEUE")

    # LLM (query side; not used during ingestion)
    groq_api_key: str = Field(default="", alias="GROQ_API_KEY")




    @field_validator("database_url")
    @classmethod
    def database_url_is_postgres(cls, value: str) -> str:
        if value.startswith("postgresql://") or value.startswith("postgresql+psycopg://"):
            return value
        raise ValueError("database_url must be a PostgreSQL URL")

    @field_validator("qdrant_url")
    @classmethod
    def qdrant_url_is_http(cls, value: str) -> str:
        if value.startswith("http://") or value.startswith("https://"):
            return value
        raise ValueError("qdrant_url must be an HTTP URL")

    @field_validator("csrag_max_page_size", "csrag_max_pdf_size_mb")
    @classmethod
    def must_be_positive(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("must be positive")
        return value


@lru_cache
def get_settings() -> Settings:
    """Return a process-wide cached Settings instance."""
    return Settings()
