"""Example queries offered by the API (and shown as buttons in the UI)."""

from __future__ import annotations

EXAMPLE_QUERIES: list[dict[str, str]] = [
    {
        "query": "Show t-bone collisions but exclude silver vehicles",
        "highlights": "exclusion filter",
    },
    {
        "query": "Vehicle loses traction in desert with clear weather",
        "highlights": "vehicle-control correction",
    },
    {
        "query": "Red light violations in heavy rain",
        "highlights": "event + weather",
    },
    {
        "query": "Tailgating events on Kenworth T680 2022",
        "highlights": "vehicle-model correction",
    },
    {
        "query": "Collisions that did not hit guardrail",
        "highlights": "negation",
    },
]
