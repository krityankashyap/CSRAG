from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Process configuration loaded once from the environment."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    app_name: str = "scrag"
    environment: str = "local"
    log_level: str = "INFO"
    database_url: str
    qdrant_url: str = "http://localhost:6333"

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
