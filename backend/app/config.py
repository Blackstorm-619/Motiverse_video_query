"""Application settings, read from environment variables and an optional ``.env`` file."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]
SAMPLE_DATA_PATH = REPO_ROOT / "data" / "sample_videos.tsv"

ParserName = Literal["stub", "bedrock"]


class Settings(BaseSettings):
    """All runtime configuration. Every field can be set by env var (case-insensitive)."""

    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Which parser turns text into a metadata filter.
    query_parser: ParserName = "stub"

    # Dataset source. Precedence: DATA_PATH, then S3_BUCKET + S3_KEY, then the bundled sample.
    data_path: Path | None = None
    s3_bucket: str | None = None
    s3_key: str | None = None

    # Bedrock. Credentials come from the standard AWS chain, never from this file.
    aws_region: str = "us-east-1"
    bedrock_model_id: str = "us.anthropic.claude-opus-5-6"
    # Model retried when the main model declines a request. Set to "" to disable.
    bedrock_fallback_model_id: str = "us.anthropic.claude-opus-4-8"
    bedrock_effort: Literal["low", "medium", "high", "xhigh", "max"] = "medium"
    bedrock_max_tokens: int = 16000

    # How many unique values per column are listed in the prompt.
    llm_unique_values_per_column: int = 100


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings (cached)."""
    return Settings()
