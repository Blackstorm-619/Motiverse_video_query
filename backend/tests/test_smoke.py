"""Offline smoke tests: synthetic sample + stub parser, no network or credentials."""

from __future__ import annotations

import json

import pytest

from app.cli import main
from app.config import SAMPLE_DATA_PATH


def run_cli(capsys: pytest.CaptureFixture[str], query: str) -> dict:
    code = main([query, "--parser", "stub", "--data", str(SAMPLE_DATA_PATH), "--json"])
    assert code == 0
    return json.loads(capsys.readouterr().out)


@pytest.mark.parametrize(
    ("query", "expected_ids", "expected_corrections"),
    [
        (
            "Show t-bone collisions but exclude silver vehicles",
            ["9100000002", "9100000004"],
            [],
        ),
        (
            "Vehicle loses traction in desert with clear weather",
            ["9100000012"],
            ["vehicle_control"],
        ),
        (
            "Red light violations in heavy rain",
            ["9100000015", "9100000017"],
            [],
        ),
    ],
)
def test_readme_queries_offline(
    capsys: pytest.CaptureFixture[str],
    query: str,
    expected_ids: list[str],
    expected_corrections: list[str],
) -> None:
    out = run_cli(capsys, query)
    assert out["parser"] == "stub"
    assert out["camera_ids"] == expected_ids
    assert out["corrections"] == expected_corrections
    assert out["parse_error"] is None


def test_sample_data_is_synthetic() -> None:
    import pandas as pd

    df = pd.read_csv(SAMPLE_DATA_PATH, sep="\t")
    assert len(df) == 30
    assert df["driver_name"].str.startswith("Synthetic Driver").all()
