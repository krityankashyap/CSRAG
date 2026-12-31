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

    csrag_max_page_size: int = Field(default= 500, alias="CSRAG_MAX_PAGE_SIZE")
    csrag_max_pdf_size: int = Field(default= 50_000_000, alias="CSRAG_MAX_PDF_SIZE")
    pdf_do_ocr: bool = Field(default= True, alias="CSRAG_PDF_DO_OCR")

    csrag_max_chunk_size: int = Field(default= 500, alias="CSRAG_MAX_CHUNK_SIZE")
    csrag_chunk_overlap_words: int = Field(default= 50, alias="CSRAG_CHUNK_OVERLAP_WORDS")

    csrag_qdrant_collection: str = Field(default= "csrag", alias="CSRAG_QDRANT_CONNECTION_NAME")
    csrag_search_k: int = Field(default= 5, alias="CSRAG_QDRANT_SEARCH_K")
    csrag_embedding_model: str = Field(default= "text-embedding-3-small", alias="CSRAG_EMBEDDING_MODEL")
    csrag_upload_dir: str = Field(default= "uploads", alias="CSRAG_UPLOAD_DIR")
    openai_api_key: str = Field(default= "", alias="OPENAI_API_KEY")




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

    @field_validator("csrag_max_page_size", "csrag_max_pdf_size")
    @classmethod
    def must_be_positive(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("must be positive")
        return value
    
    @field_validator("csrag_max_chunk_size", "csrag_chunk_overlap_words", "csrag_search_k")
    @classmethod
    def chunk_limits_are_positive(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("must be positive")
        return value
