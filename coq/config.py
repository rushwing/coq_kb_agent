"""Application configuration loaded from environment / .env file."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # LLM
    anthropic_api_key: str = Field(..., description="Anthropic API key for Claude")

    # Embeddings
    openai_api_key: str | None = Field(None, description="OpenAI API key for embeddings")
    embedding_model: str = Field(
        "text-embedding-3-small", description="OpenAI embedding model name"
    )

    # Qdrant
    qdrant_url: str = Field("http://localhost:6333", description="Qdrant instance URL")
    qdrant_api_key: str | None = Field(None, description="Qdrant API key (cloud deployments)")

    # Notion (optional)
    notion_api_key: str | None = Field(None, description="Notion integration token")

    # Paths
    kb_root_dir: Path = Field(
        Path("./knowledge_base"), description="Root directory for knowledge base files"
    )
    ingest_log_dir: Path = Field(
        Path("./logs"), description="Directory for ingest log files"
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached Settings instance loaded from environment."""
    return Settings()
