"""Apply a metadata filter to the dataset with substring and fuzzy matching.

Ported unchanged from the original notebook (``smart_semantic_filter``); the nested
helpers are now module-level functions.
"""

from __future__ import annotations

import ast
import logging
from typing import Any

import pandas as pd

logger = logging.getLogger(__name__)

EXCLUSION_OPERATORS = ["$ne", "not", "$not", "exclude"]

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


def smart_semantic_filter(df: pd.DataFrame, metadata_filter: dict[str, Any]) -> pd.DataFrame:
    """Return the rows of ``df`` that match every entry of ``metadata_filter``.

    A list value matches if any item matches. A dict with ``$ne``/``not``/``$not``/``exclude``
    removes matching rows. Keys that are not columns are skipped.
    """
    filtered_df = df.copy()

    for column, filter_value in metadata_filter.items():
        # KNOWN BUG B4 (fix in milestone 3): unknown columns are skipped silently.
        if column not in df.columns:
            continue

        if isinstance(filter_value, dict) and any(op in filter_value for op in EXCLUSION_OPERATORS):
            exclude_value = None
            if "$ne" in filter_value:
                exclude_value = filter_value["$ne"]
            elif "not" in filter_value:
                exclude_value = filter_value["not"]
            elif "$not" in filter_value:
                exclude_value = filter_value["$not"]
            elif "exclude" in filter_value:
                exclude_value = filter_value["exclude"]

            logger.info("Applying exclusion filter: %s != %s", column, exclude_value)

            col_series = filtered_df[column].fillna("").astype(str)

            # KNOWN BUG B1 (fix in milestone 3): exclusion uses plain substring matching,
            # so "Silver SUV" does not exclude "Silver Volkswagen Atlas SUV".
            if isinstance(exclude_value, list):
                matches_any = pd.Series(False, index=filtered_df.index)
                for item in exclude_value:
                    matches = col_series.apply(lambda x: value_contains_text(x, str(item)))
                    matches_any = matches_any | matches

                exclusion_mask = ~matches_any
            else:
                exclusion_mask = ~col_series.apply(
                    lambda x: value_contains_text(x, str(exclude_value))
                )

            filtered_df = filtered_df[exclusion_mask]
            continue

        if column == "road_type" and "rural" in str(filter_value).lower():
            road_type_mask = filtered_df["road_type"].apply(
                lambda x: value_contains_text(x, "rural")
            )
            location_mask = filtered_df["location"].apply(
                lambda x: value_contains_text(x, "rural")
            )

            combined_mask = road_type_mask | location_mask
            filtered_df = filtered_df[combined_mask]
        elif column == "street_name":
            mask = filtered_df[column].apply(lambda x: street_name_match(x, str(filter_value)))
            filtered_df = filtered_df[mask]
        elif column == "vehicles_seen_with_color" or column == "objects_hit":
            if isinstance(filter_value, list):
                mask = pd.Series([False] * len(filtered_df), index=filtered_df.index)
                for item in filter_value:
                    item_mask = filtered_df[column].apply(
                        lambda x: vehicle_color_type_match(x, str(item))
                    )
                    mask = mask | item_mask
            else:
                mask = filtered_df[column].apply(
                    lambda x: vehicle_color_type_match(x, str(filter_value))
                )
            filtered_df = filtered_df[mask]
        else:
            if isinstance(filter_value, list):
                mask = pd.Series([False] * len(filtered_df), index=filtered_df.index)
                for item in filter_value:
                    item_mask = filtered_df[column].apply(
                        lambda x: value_contains_text(x, str(item))
                    )
                    mask = mask | item_mask
            else:
                mask = filtered_df[column].apply(
                    lambda x: value_contains_text(x, str(filter_value))
                )
            filtered_df = filtered_df[mask]

    return filtered_df
