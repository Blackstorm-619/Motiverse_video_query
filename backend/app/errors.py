"""Structured errors for the query pipeline.

Each error carries a stable machine-readable ``code`` and the HTTP status an API
should answer with, so callers never have to inspect messages.
"""

from __future__ import annotations

from typing import Any


class QueryError(Exception):
    """Base class: the query could not be answered."""

    code = "query_error"
    status_code = 500

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message

    def to_dict(self) -> dict[str, Any]:
        return {"error": {"code": self.code, "message": self.message}}


class InvalidQueryError(QueryError):
    """The user's query is empty, too long, or otherwise unacceptable."""

    code = "invalid_query"
    status_code = 400


class ParserNotConfiguredError(QueryError):
    """The LLM parser cannot run here (missing or rejected AWS credentials)."""

    code = "llm_not_configured"
    status_code = 503


class ParserUnavailableError(QueryError):
    """The LLM call failed (network error, throttling, server error)."""

    code = "llm_unavailable"
    status_code = 502


class ParserTimeoutError(ParserUnavailableError):
    """The LLM call timed out after all retries."""

    code = "llm_timeout"
    status_code = 504


class ParserRefusedError(QueryError):
    """The model declined the request."""

    code = "llm_refused"
    status_code = 502


class ParserOutputError(QueryError):
    """The model replied, but not with a usable filter."""

    code = "llm_bad_output"
    status_code = 502
