"""Validate user queries and the metadata filters that parsers produce."""

from __future__ import annotations

import json
import re
from typing import Any

from .errors import InvalidQueryError, ParserOutputError

EXCLUSION_OPERATORS = ("$ne", "not", "$not", "exclude")
SCALAR_TYPES = (str, int, float)

_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_FENCE = re.compile(r"^```[a-zA-Z]*\s*\n?(?P<body>.*?)\n?\s*```$", re.DOTALL)
_OBJECT = re.compile(r"\{.*\}", re.DOTALL)


def validate_query(query: str, max_chars: int) -> str:
    """Return the cleaned query, or raise ``InvalidQueryError``."""
    if not isinstance(query, str):
        raise InvalidQueryError("Query must be a string.")
    cleaned = _CONTROL_CHARS.sub(" ", query).strip()
    if not cleaned:
        raise InvalidQueryError("Query is empty.")
    if len(cleaned) > max_chars:
        raise InvalidQueryError(f"Query is too long ({len(cleaned)} characters; limit {max_chars}).")
    # The prompt wraps the query in <user_query> tags; the query may not contain them.
    if "user_query" in cleaned.lower():
        raise InvalidQueryError("Query contains reserved text.")
    return cleaned


def extract_json_object(text: str) -> dict[str, Any]:
    """Parse the model's reply into a JSON object.

    Accepts bare JSON, JSON inside a markdown code fence, or a JSON object embedded
    in surrounding prose. Raises ``ParserOutputError`` otherwise.
    """
    body = text.strip()
    fence = _FENCE.match(body)
    if fence:
        body = fence.group("body").strip()
    try:
        obj = json.loads(body)
    except json.JSONDecodeError:
        match = _OBJECT.search(body)
        if not match:
            raise ParserOutputError("Model reply contained no JSON object.") from None
        try:
            obj = json.loads(match.group())
        except json.JSONDecodeError as e:
            raise ParserOutputError("Model reply contained malformed JSON.") from e
    if not isinstance(obj, dict):
        raise ParserOutputError("Model reply was JSON but not an object.")
    return obj


def _is_scalar(value: Any) -> bool:
    # bool is a subclass of int but is never a meaningful filter value here.
    return isinstance(value, SCALAR_TYPES) and not isinstance(value, bool)


def _clean_list(key: str, values: list[Any], notes: list[str]) -> list[Any]:
    kept = [v for v in values if _is_scalar(v) and str(v).strip()]
    if len(kept) != len(values):
        notes.append(f"Dropped {len(values) - len(kept)} unusable value(s) from filter '{key}'.")
    return kept


def validate_metadata_filter(raw: Any) -> tuple[dict[str, Any], list[str]]:
    """Check a parser's filter and drop entries the filter engine cannot apply.

    Allowed values: a string or number; a non-empty list of them; or a dict with one
    exclusion operator (``$ne``, ``not``, ``$not``, ``exclude``) whose value is one of
    those. Returns the cleaned filter and human-readable notes about anything dropped.
    Raises ``ParserOutputError`` if ``raw`` is not a dict at all.
    """
    if not isinstance(raw, dict):
        raise ParserOutputError("metadata_filter must be a JSON object.")

    clean: dict[str, Any] = {}
    notes: list[str] = []
    for key, value in raw.items():
        if not isinstance(key, str) or not key.strip():
            notes.append(f"Dropped filter with invalid key {key!r}.")
            continue

        if _is_scalar(value):
            if str(value).strip():
                clean[key] = value
            else:
                notes.append(f"Dropped filter '{key}': empty value.")
        elif isinstance(value, list):
            kept = _clean_list(key, value, notes)
            if kept:
                clean[key] = kept
            else:
                notes.append(f"Dropped filter '{key}': no usable values.")
        elif isinstance(value, dict):
            ops = [op for op in EXCLUSION_OPERATORS if op in value]
            if not ops:
                notes.append(f"Dropped filter '{key}': unsupported operator {sorted(value)}.")
                continue
            op = ops[0]
            excluded = value[op]
            if _is_scalar(excluded) and str(excluded).strip():
                clean[key] = {op: excluded}
            elif isinstance(excluded, list) and (kept := _clean_list(key, excluded, notes)):
                clean[key] = {op: kept}
            else:
                notes.append(f"Dropped filter '{key}': exclusion has no usable values.")
        else:
            notes.append(f"Dropped filter '{key}': unsupported value type {type(value).__name__}.")
    return clean, notes
