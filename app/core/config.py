"""All settings in one place. Values come from environment variables or a local .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # extra="ignore": .env also holds Docker Compose values that the app does not read.
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["local", "dev", "qa", "staging", "production"] = "local"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    # Holds a password, so it is a SecretStr: printing the settings never shows it.
    database_url: SecretStr | None = None

    # Uploads. Files are kept in a private folder that no URL points to.
    storage_dir: Path = Path("storage")
    max_upload_mb: int = 20

    # P3 contract (p3-t2-lms, docs/adr/0002-identity-token-contract.md).
    p3_base_url: str = "http://localhost:8080"
    jwt_issuer: str = "lms-identity-service"
    jwt_audience: str = "lms-api"
    jwks_url: str = "http://identity-service:8081/.well-known/jwks.json"

    # Local models (Ollama).
    ollama_base_url: str = "http://localhost:11434"
    llm_model: str = "llama3.2:3b"
    embedding_model: str = "nomic-embed-text"

    # Vector database (Qdrant).
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: SecretStr | None = None
    qdrant_collection: str = "lms_chunks"

    # Embedding configuration.
    embedding_dimensions: int = 768

    # Vector retrieval configuration.
    max_top_k: int = 20
    similarity_threshold: float | None = None

    # Starting points from the design doc. Tune them with the evaluation questions.
    chunk_size: int = 900
    chunk_overlap: int = 150
    top_k: int = 5

    @property
    def docs_enabled(self) -> bool:
        """Swagger is open everywhere except production."""
        return self.app_env != "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
