"""Domain rules that correct the filter produced by the parser.

Each rule takes the filter (and the original query) and returns the corrected filter.
The logic is ported unchanged from the original notebook; the rules mutate the filter
they are given, so ``apply_corrections`` copies it first.
"""

from __future__ import annotations

import copy
import logging
import re
from typing import Any, Callable

import pandas as pd

logger = logging.getLogger(__name__)

MetadataFilter = dict[str, Any]

VEHICLE_MODELS = [
    "kenworth t680",
    "kenworth t880",
    "kenworth w900",
    "ford f-150",
    "ford f-250",
    "ford f-350",
    "ford f-450",
    "chevrolet silverado",
    "freightliner cascadia",
    "peterbilt 379",
    "peterbilt 579",
    "mack anthem",
    "volvo vnl",
]

CONTROL_KEYWORDS = [
    "loses traction",
    "lost control",
    "loses control",
    "vehicle control",
    "traction",
]

SURFACE_KEYWORDS = ["asphalt", "concrete", "gravel", "wet", "dry", "ice", "snow"]

NEGATION_PATTERNS = ["did not", "not hit", "without hitting", "didn't hit", "never hit"]

COLLISION_WORDS = ["collision", "accident", "crash"]


def fix_vehicle_model_filters(
    metadata_filter: MetadataFilter, query: str, df: pd.DataFrame
) -> MetadataFilter:
    """Route a named vehicle model (e.g. "Kenworth T680") to ``vehicle_name``, plus its year."""
    query_lower = query.lower()

    mentioned_model = None
    for model in VEHICLE_MODELS:
        if model in query_lower:
            mentioned_model = model
            break

    if mentioned_model:
        vehicle_names = df["vehicle_name"].dropna().unique()

        matching_names = []
        for name in vehicle_names:
            name_lower = str(name).lower()
            if mentioned_model.replace(" ", "") in name_lower.replace(" ", ""):
                matching_names.append(name)

        if matching_names:
            if "vehicles_seen_with_color" in metadata_filter:
                del metadata_filter["vehicles_seen_with_color"]
            if "objects_seen" in metadata_filter:
                del metadata_filter["objects_seen"]

            metadata_filter["vehicle_name"] = matching_names[0]

            year_match = re.search(r"\b(20\d{2})\b", query)
            if year_match:
                year = year_match.group(1)
                vehicle_years = df["vehicle_year"].dropna().unique()
                year_variants = [f"{year}.0", year]
                for year_variant in year_variants:
                    if year_variant in [str(y) for y in vehicle_years]:
                        metadata_filter["vehicle_year"] = year_variant
                        break

    return metadata_filter


def fix_vehicle_control_filters(metadata_filter: MetadataFilter, query: str) -> MetadataFilter:
    """Map "loses traction"/"lost control" to ``extra_details``, not collision or surface fields."""
    query_lower = query.lower()

    is_control_query = any(keyword in query_lower for keyword in CONTROL_KEYWORDS)

    if is_control_query:
        if "collision_type" in metadata_filter:
            del metadata_filter["collision_type"]
        if "road_surface" in metadata_filter:
            if not any(keyword in query_lower for keyword in SURFACE_KEYWORDS):
                del metadata_filter["road_surface"]

        if "extra_details" not in metadata_filter:
            metadata_filter["extra_details"] = "vehicle lost control"

    return metadata_filter


def fix_traffic_signal_filters(metadata_filter: MetadataFilter, query: str) -> MetadataFilter:
    """Move "traffic signal" from ``objects_seen`` to ``road_signs``."""
    query_lower = query.lower()

    if "traffic signal" in query_lower:
        if "objects_seen" in metadata_filter:
            objects_seen = metadata_filter["objects_seen"]
            if isinstance(objects_seen, list):
                filtered_objects = [
                    obj
                    for obj in objects_seen
                    if isinstance(obj, str) and "traffic signal" not in obj.lower()
                ]
                if filtered_objects:
                    metadata_filter["objects_seen"] = filtered_objects
                else:
                    del metadata_filter["objects_seen"]
            elif "traffic signal" in str(objects_seen).lower():
                del metadata_filter["objects_seen"]

        if "road_signs" not in metadata_filter:
            metadata_filter["road_signs"] = "traffic signal"
        elif isinstance(metadata_filter["road_signs"], list):
            if "traffic signal" not in metadata_filter["road_signs"]:
                metadata_filter["road_signs"].append("traffic signal")
        elif "traffic signal" not in str(metadata_filter["road_signs"]).lower():
            metadata_filter["road_signs"] = [
                metadata_filter["road_signs"],
                "traffic signal",
            ]

    return metadata_filter


def fix_negation_filters(metadata_filter: MetadataFilter, query: str) -> MetadataFilter:
    """For "collisions that did not hit X", drop enumerated collision types; keep event_type."""
    query_lower = query.lower()

    has_negation = any(pattern in query_lower for pattern in NEGATION_PATTERNS)

    if has_negation and "collision" in query_lower:
        if "collision_type" in metadata_filter and isinstance(
            metadata_filter["collision_type"], list
        ):
            del metadata_filter["collision_type"]

        metadata_filter["event_type"] = "collision"

    return metadata_filter


def move_hit_vehicles_to_objects_hit(
    metadata_filter: MetadataFilter, query: str
) -> MetadataFilter:
    """In collision queries, a vehicle named in full was the one hit: move it to ``objects_hit``."""
    query_lower = query.lower()

    is_collision_query = (
        any(word in query_lower for word in COLLISION_WORDS)
        or metadata_filter.get("event_type") == "collision"
    )

    if is_collision_query and "vehicles_seen_with_color" in metadata_filter:
        vehicles = metadata_filter["vehicles_seen_with_color"]
        vehicles_to_move = []

        for vehicle in vehicles if isinstance(vehicles, list) else [vehicles]:
            # Skip if vehicle is a dict (like negation filters)
            if isinstance(vehicle, dict):
                continue

            vehicle_lower = str(vehicle).lower()
            vehicle_words = vehicle_lower.split()

            if len(vehicle_words) >= 2:
                words_in_query = [word in query_lower for word in vehicle_words]
                all_words_match = all(words_in_query)

                if all_words_match:
                    vehicles_to_move.append(vehicle)

        if vehicles_to_move:
            if "objects_hit" not in metadata_filter:
                metadata_filter["objects_hit"] = []
            elif not isinstance(metadata_filter["objects_hit"], list):
                metadata_filter["objects_hit"] = [metadata_filter["objects_hit"]]

            for vehicle in vehicles_to_move:
                if vehicle not in metadata_filter["objects_hit"]:
                    metadata_filter["objects_hit"].append(vehicle)

            if isinstance(vehicles, list):
                remaining_vehicles = [v for v in vehicles if v not in vehicles_to_move]
                if remaining_vehicles:
                    metadata_filter["vehicles_seen_with_color"] = remaining_vehicles
                else:
                    del metadata_filter["vehicles_seen_with_color"]
            else:
                if vehicles in vehicles_to_move:
                    del metadata_filter["vehicles_seen_with_color"]

    return metadata_filter


Rule = Callable[[MetadataFilter, str, pd.DataFrame], MetadataFilter]

# Applied in this order, as in the notebook.
RULES: list[tuple[str, Rule]] = [
    ("vehicle_model", fix_vehicle_model_filters),
    ("vehicle_control", lambda f, q, _df: fix_vehicle_control_filters(f, q)),
    ("traffic_signal", lambda f, q, _df: fix_traffic_signal_filters(f, q)),
    ("negation", lambda f, q, _df: fix_negation_filters(f, q)),
    ("hit_vehicle", lambda f, q, _df: move_hit_vehicles_to_objects_hit(f, q)),
]


RULE_DESCRIPTIONS: dict[str, str] = {
    "vehicle_model": "Named vehicle model routed to vehicle_name (and vehicle_year)",
    "vehicle_control": "Loss of traction/control mapped to extra_details, not collision or surface",
    "traffic_signal": "'Traffic signal' moved from objects_seen to road_signs",
    "negation": "Negated collision query: kept event_type, dropped enumerated collision types",
    "hit_vehicle": "Vehicle named in a collision query moved to objects_hit",
}


def apply_corrections(
    metadata_filter: MetadataFilter, query: str, df: pd.DataFrame
) -> tuple[MetadataFilter, list[str]]:
    """Run every rule in order. Returns the corrected filter and the names of rules that changed it.

    A rule that raises is logged and skipped, as in the notebook.
    """
    current = copy.deepcopy(metadata_filter)
    applied: list[str] = []
    for name, rule in RULES:
        before = copy.deepcopy(current)
        try:
            current = rule(current, query, df)
        except Exception:
            logger.exception("Correction rule %r failed; skipping it", name)
            current = before
            continue
        if current != before:
            applied.append(name)
    return current, applied
