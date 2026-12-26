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
    # Per-attempt timeout and retry count for the model call (the SDK retries
    # connection errors, 408/409/429 and 5xx with backoff).
    bedrock_timeout_seconds: float = 120.0
    bedrock_max_retries: int = 2

    # How many unique values per column are listed in the prompt.
    llm_unique_values_per_column: int = 100

    # Longest accepted query, in characters.
    max_query_chars: int = 300

    # HTTP API. CORS_ORIGINS is a JSON list, e.g. ["http://localhost:5173"].
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    # Most result rows returned by one /api/query call.
    max_result_rows: int = 200

    # S3 dataset download (boto3 / botocore).
    s3_connect_timeout_seconds: float = 5.0
    s3_read_timeout_seconds: float = 30.0
    s3_max_attempts: int = 3


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings (cached)."""
    return Settings()
