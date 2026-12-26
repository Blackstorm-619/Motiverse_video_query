"""End-to-end query: parse, correct, filter."""

from __future__ import annotations

import copy
import time
from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from .corrections import apply_corrections
from .filtering import smart_semantic_filter
from .parsers import QueryParser


@dataclass
class QueryResult:
    """Everything produced for one query, including the intermediate filters."""

    query: str
    parser: str
    raw_filter: dict[str, Any]
    final_filter: dict[str, Any]
    corrections: list[str]
    results: pd.DataFrame
    parse_error: str | None = None
    latency_ms: float = 0.0
    notes: list[str] = field(default_factory=list)

    @property
    def camera_ids(self) -> list[Any]:
        if "camera_media_id" not in self.results.columns:
            return []
        return self.results["camera_media_id"].tolist()


def run_query(query: str, parser: QueryParser, df: pd.DataFrame) -> QueryResult:
    """Parse ``query``, apply the domain corrections, and filter ``df``."""
    started = time.perf_counter()
    parsed = parser.parse(query)
    raw_filter = copy.deepcopy(parsed.metadata_filter)
    notes: list[str] = []

    if parsed.strict_json and parsed.error is None:
        final_filter, corrections = apply_corrections(raw_filter, query, df)
    else:
        # KNOWN BUG B3 (fix in milestone 3): as in the notebook, a reply that was not
        # pure JSON skips every correction.
        final_filter, corrections = copy.deepcopy(raw_filter), []
        if not parsed.strict_json:
            notes.append("model reply was not pure JSON; corrections skipped")

    results = smart_semantic_filter(df, final_filter)
    return QueryResult(
        query=query,
        parser=parser.name,
        raw_filter=raw_filter,
        final_filter=final_filter,
        corrections=corrections,
        results=results,
        parse_error=parsed.error,
        latency_ms=(time.perf_counter() - started) * 1000,
        notes=notes,
    )
