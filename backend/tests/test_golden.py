"""Golden end-to-end tests: saved model reply -> validation -> corrections -> filtering.

Each case in golden/cases.json pins the exact correction rules that fire, the final
filter, and the row IDs returned from data/sample_videos.tsv. A change to the prompt
handling, a correction rule, or the filter engine that alters any of these fails here.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.pipeline import run_query

CASES = json.loads((Path(__file__).parent / "golden" / "cases.json").read_text(encoding="utf-8"))["cases"]


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_golden(case, df, make_bedrock) -> None:
    parser, _ = make_bedrock(case["reply"])
    result = run_query(case["query"], parser, df)

    assert result.corrections == case["expected_corrections"]
    assert result.final_filter == case["expected_final_filter"]
    assert [str(i) for i in result.camera_ids] == case["expected_ids"]
    assert result.notes == []


def test_golden_cases_cover_every_correction_rule() -> None:
    from app.corrections import RULES

    fired = {rule for case in CASES for rule in case["expected_corrections"]}
    assert fired == {name for name, _ in RULES}


def test_golden_cases_include_readme_queries() -> None:
    readme = Path(__file__).resolve().parents[2] / "README.md"
    text = readme.read_text(encoding="utf-8")
    for case in CASES:
        if case["id"].startswith("readme-"):
            assert case["query"] in text, case["id"]
