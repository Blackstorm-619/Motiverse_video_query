"""Filter engine: B1 (exclusions on vehicle columns), B4 (unknown columns), B6 (empty results)."""

from __future__ import annotations

import logging

import pandas as pd
import pytest

from app.filtering import smart_semantic_filter, unknown_filter_columns
from app.pipeline import run_query

from .conftest import reply

# Claude's actual reply to the README query, saved in the original notebook's output.
README_QUERY = "Show t-bone collisions but exclude silver vehicles"
README_REPLY = reply(
    {
        "event_type": "collision",
        "collision_type": "t-bone",
        "vehicles_seen_with_color": {
            "not": ["Silver SUV", "Silver sedan", "Silver pickup truck", "Silver car", "Silver van"]
        },
    }
)


# --------------------------------------------------------------------------- B1


def test_b1_readme_query_excludes_silver_vehicle_described_by_model(df, make_bedrock) -> None:
    parser, _ = make_bedrock(README_REPLY)
    result = run_query(README_QUERY, parser, df)

    ids = [str(i) for i in result.camera_ids]
    # 9100000001 has 'Silver Volkswagen Atlas SUV'; before the fix it was returned.
    assert "9100000001" not in ids
    assert "9100000003" not in ids  # 'Silver SUV'
    assert ids == ["9100000002", "9100000004"]
    for vehicles in result.results["vehicles_seen_with_color"]:
        assert "silver" not in vehicles.lower()


def test_b1_exclusion_uses_color_and_type_match() -> None:
    frame = pd.DataFrame(
        {
            "vehicles_seen_with_color": [
                "['Silver Volkswagen Atlas SUV']",
                "['Silver sedan']",
                "['Red SUV', 'Silver sedan']",
                "['Red SUV']",
            ]
        }
    )
    kept = smart_semantic_filter(frame, {"vehicles_seen_with_color": {"$ne": "Silver SUV"}})
    # Only the row containing one vehicle that is both silver and an SUV is excluded.
    assert kept.index.tolist() == [1, 2, 3]


def test_b1_single_word_exclusion_still_substring(df) -> None:
    kept = smart_semantic_filter(df, {"event_type": "collision", "objects_hit": {"$ne": "guardrail"}})
    assert not kept["objects_hit"].str.contains("guardrail").any()
    assert len(kept) == 9


# --------------------------------------------------------------------------- B4


def test_b4_unknown_column_is_reported(df, make_bedrock, caplog) -> None:
    parser, _ = make_bedrock(reply({"event_type": "tailgating", "speed_mph": "70"}))
    with caplog.at_level(logging.WARNING):
        result = run_query("tailgating above 70 mph", parser, df)

    assert result.notes == ["Ignored filter 'speed_mph': the dataset has no such column."]
    assert "speed_mph" in caplog.text
    assert len(result.results) == 3  # event_type still applied


def test_b4_unknown_filter_columns_helper(df) -> None:
    assert unknown_filter_columns(df, {"weather": "clear", "nope": 1}) == ["nope"]


# --------------------------------------------------------------------------- B6


@pytest.mark.parametrize(
    "metadata_filter",
    [
        {"weather": "no-such-weather", "terrain": "desert"},  # zero rows, then another filter
        {"weather": "no-such-weather", "vehicles_seen_with_color": ["Silver SUV"]},
        {"weather": "no-such-weather", "street_name": "Main Ave"},
        {"weather": "no-such-weather", "road_type": "rural"},
        {"weather": "no-such-weather", "objects_hit": {"not": "deer"}},
    ],
)
def test_b6_empty_result_keeps_columns(df, metadata_filter) -> None:
    out = smart_semantic_filter(df, metadata_filter)
    assert len(out) == 0
    assert list(out.columns) == list(df.columns)


def test_b6_empty_result_through_pipeline_has_camera_ids(df, make_bedrock) -> None:
    parser, _ = make_bedrock(reply({"objects_seen": ["cars"], "extra_details": "heavy traffic"}))
    result = run_query("heavy traffic near traffic signal", parser, df)
    assert len(result.results) == 0
    assert "camera_media_id" in result.results.columns


# --------------------------------------------------------------------------- unchanged behaviour


def test_street_abbreviation_and_rural_special_case(df) -> None:
    assert len(smart_semantic_filter(df, {"street_name": "Main Avenue"})) == 2
    rural = smart_semantic_filter(df, {"road_type": "rural"})
    assert set(rural["camera_media_id"].astype(str)) == {"9100000002", "9100000007", "9100000029"}
