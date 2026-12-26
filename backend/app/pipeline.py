"""End-to-end query: validate, parse, check the filter, correct, filter."""

from __future__ import annotations

import copy
import logging
import time
from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from .corrections import apply_corrections
from .filtering import smart_semantic_filter, unknown_filter_columns
from .parsers import QueryParser
from .schema import validate_metadata_filter, validate_query

logger = logging.getLogger(__name__)

DEFAULT_MAX_QUERY_CHARS = 300


@dataclass
class QueryResult:
    """Everything produced for one successful query, including the intermediate filters."""

    query: str
    parser: str
    raw_filter: Any  # exactly what the parser returned
    final_filter: dict[str, Any]  # after validation and corrections; what was applied
    corrections: list[str]
    results: pd.DataFrame
    latency_ms: float = 0.0
    notes: list[str] = field(default_factory=list)

    @property
    def camera_ids(self) -> list[Any]:
        if "camera_media_id" not in self.results.columns:
            return []
        return self.results["camera_media_id"].tolist()


def run_query(
    query: str,
    parser: QueryParser,
    df: pd.DataFrame,
    max_query_chars: int = DEFAULT_MAX_QUERY_CHARS,
) -> QueryResult:
    """Answer ``query`` against ``df``.

    Raises a ``QueryError`` subclass (``InvalidQueryError``, ``Parser*Error``) instead of
    returning a partial answer; a failed parse never turns into "all rows".
    """
    started = time.perf_counter()
    query = validate_query(query, max_query_chars)

    parsed = parser.parse(query)
    raw_filter = copy.deepcopy(parsed.metadata_filter)

    checked, notes = validate_metadata_filter(parsed.metadata_filter)
    for note in notes:
        logger.warning("%s (query=%r)", note, query)
    final_filter, corrections = apply_corrections(checked, query, df)

    # smart_semantic_filter logs these; they are also returned so callers can show them.
    for column in unknown_filter_columns(df, final_filter):
        notes.append(f"Ignored filter '{column}': the dataset has no such column.")

    results = smart_semantic_filter(df, final_filter)

    return QueryResult(
        query=query,
        parser=parser.name,
        raw_filter=raw_filter,
        final_filter=final_filter,
        corrections=corrections,
        results=results,
        latency_ms=(time.perf_counter() - started) * 1000,
        notes=notes,
    )
