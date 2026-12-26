"""Apply a metadata filter to the dataset with substring and fuzzy matching.

Ported from the original notebook (``smart_semantic_filter``). The matching helpers
are unchanged; the filter loop was fixed so exclusions use the column's own matcher
and empty results keep their columns.
"""

from __future__ import annotations

import ast
import logging
from typing import Any, Callable

import pandas as pd

from .schema import EXCLUSION_OPERATORS

logger = logging.getLogger(__name__)

STREET_ABBREVIATIONS = {
    "avenue": "ave",
    "ave": "avenue",
    "street": "st",
    "st": "street",
    "road": "rd",
    "rd": "road",
    "boulevard": "blvd",
    "blvd": "boulevard",
    "drive": "dr",
    "dr": "drive",
    "lane": "ln",
    "ln": "lane",
}


def value_contains_text(value: Any, search_text: str) -> bool:
    """True if ``search_text`` is a case-insensitive substring of the cell or of any list item."""
    if pd.isna(value) or value is None:
        return False

    value_str = str(value).lower()
    search_text = search_text.lower()

    if search_text in value_str:
        return True

    if value_str.startswith("[") and value_str.endswith("]"):
        try:
            parsed_list = ast.literal_eval(str(value))
            if isinstance(parsed_list, list):
                for item in parsed_list:
                    if search_text in str(item).lower():
                        return True
        except (ValueError, SyntaxError):
            pass

    return False


def street_name_match(actual_street: Any, search_street: str) -> bool:
    """Match street names in either direction, treating "Ave"/"Avenue" etc. as equal."""
    if pd.isna(actual_street) or actual_street is None:
        return False

    actual = str(actual_street).lower()
    search = str(search_street).lower()

    if search in actual or actual in search:
        return True

    search_words = search.split()
    actual_words = actual.split()

    for i, word in enumerate(search_words):
        if word in STREET_ABBREVIATIONS:
            search_words[i] = STREET_ABBREVIATIONS[word]

    for i, word in enumerate(actual_words):
        if word in STREET_ABBREVIATIONS:
            actual_words[i] = STREET_ABBREVIATIONS[word]

    search_normalized = " ".join(search_words)
    actual_normalized = " ".join(actual_words)

    return search_normalized in actual_normalized or actual_normalized in search_normalized


def vehicle_color_type_match(vehicle_list_str: Any, search_pattern: str) -> bool:
    """Match "Color Type" (e.g. "Silver SUV") against one vehicle containing both words."""
    if pd.isna(vehicle_list_str) or vehicle_list_str is None:
        return False

    search_parts = str(search_pattern).strip().split()
    if len(search_parts) < 2:
        return value_contains_text(vehicle_list_str, search_pattern)

    color = search_parts[0].lower()
    vehicle_type = " ".join(search_parts[1:]).lower()

    vehicle_str = str(vehicle_list_str).lower()

    if vehicle_str.startswith("[") and vehicle_str.endswith("]"):
        try:
            parsed_list = ast.literal_eval(str(vehicle_list_str))
            if isinstance(parsed_list, list):
                for vehicle in parsed_list:
                    vehicle_lower = str(vehicle).lower()
                    if color in vehicle_lower and vehicle_type in vehicle_lower:
                        return True
                return False
        except (ValueError, SyntaxError):
            pass

    return color in vehicle_str and vehicle_type in vehicle_str


VEHICLE_COLUMNS = ("vehicles_seen_with_color", "objects_hit")

Matcher = Callable[[Any, str], bool]


def _matcher_for(column: str) -> Matcher:
    """The comparison used for a column, for both inclusion and exclusion filters."""
    if column in VEHICLE_COLUMNS:
        return vehicle_color_type_match
    if column == "street_name":
        return street_name_match
    return value_contains_text


def _matches_any(series: pd.Series, values: list[Any], matcher: Matcher) -> pd.Series:
    """Boolean mask: rows where ``matcher`` accepts at least one of ``values``.

    Always returns dtype bool, even for an empty series. (An empty object-dtype mask
    makes ``df[mask]`` select *columns*, which silently dropped every column.)
    """
    mask = pd.Series(False, index=series.index, dtype=bool)
    for item in values:
        mask |= series.map(lambda x, item=item: matcher(x, str(item))).astype(bool)
    return mask


def _exclusion_value(filter_value: dict[str, Any]) -> Any:
    for op in EXCLUSION_OPERATORS:
        if op in filter_value:
            return filter_value[op]
    return None


def unknown_filter_columns(df: pd.DataFrame, metadata_filter: dict[str, Any]) -> list[str]:
    """Filter keys that are not columns of ``df`` (they are ignored by the filter)."""
    return [key for key in metadata_filter if key not in df.columns]


def smart_semantic_filter(df: pd.DataFrame, metadata_filter: dict[str, Any]) -> pd.DataFrame:
    """Return the rows of ``df`` that match every entry of ``metadata_filter``.

    A list value matches if any item matches. A dict with ``$ne``/``not``/``$not``/``exclude``
    removes matching rows, using the same matcher as inclusion for that column. Keys that
    are not columns are ignored with a warning (see ``unknown_filter_columns``). The
    result always keeps all of ``df``'s columns, even when no rows match.
    """
    filtered_df = df.copy()

    for column, filter_value in metadata_filter.items():
        if column not in df.columns:
            logger.warning("Ignoring filter on unknown column %r", column)
            continue

        matcher = _matcher_for(column)
        series = filtered_df[column]

        if isinstance(filter_value, dict) and any(op in filter_value for op in EXCLUSION_OPERATORS):
            exclude_value = _exclusion_value(filter_value)
            logger.info("Applying exclusion filter: %s != %s", column, exclude_value)
            excluded = exclude_value if isinstance(exclude_value, list) else [exclude_value]
            filtered_df = filtered_df.loc[~_matches_any(series, excluded, matcher)]
            continue

        values = filter_value if isinstance(filter_value, list) else [filter_value]

        if column == "road_type" and "rural" in str(filter_value).lower():
            # "rural" may be recorded in either road_type or location.
            mask = _matches_any(series, ["rural"], value_contains_text)
            if "location" in filtered_df.columns:
                mask |= _matches_any(filtered_df["location"], ["rural"], value_contains_text)
        else:
            mask = _matches_any(series, values, matcher)
        filtered_df = filtered_df.loc[mask]

    return filtered_df
