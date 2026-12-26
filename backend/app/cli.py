"""Command-line entry point: ``video-query "<query>"`` or ``python -m app.cli "<query>"``."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

import pandas as pd

from .config import get_settings
from .data import load_dataset
from .errors import QueryError
from .parsers import build_parser
from .pipeline import run_query

SUMMARY_COLUMNS = [
    "camera_media_id",
    "event_type",
    "collision_type",
    "weather",
    "terrain",
    "objects_hit",
    "vehicles_seen_with_color",
]


def _build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Search dashcam video metadata in natural language.")
    p.add_argument("query", help='e.g. "Show t-bone collisions but exclude silver vehicles"')
    p.add_argument("--parser", choices=["stub", "bedrock"], help="override QUERY_PARSER")
    p.add_argument("--data", type=Path, help="override DATA_PATH (local .tsv or .csv)")
    p.add_argument("--json", action="store_true", help="print one JSON object instead of text")
    p.add_argument("--limit", type=int, default=10, help="rows shown in the table (default 10)")
    p.add_argument("-v", "--verbose", action="store_true", help="show info logs")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_arg_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )

    settings = get_settings()
    if args.data is not None:
        settings = settings.model_copy(update={"data_path": args.data})

    dataset = load_dataset(settings)
    parser = build_parser(settings, dataset.df, args.parser)
    try:
        result = run_query(args.query, parser, dataset.df, settings.max_query_chars)
    except QueryError as e:
        if args.json:
            print(json.dumps(e.to_dict(), indent=2))
        else:
            print(f"Error [{e.code}]: {e.message}", file=sys.stderr)
        return 2

    if args.json:
        payload = {
            "query": result.query,
            "parser": result.parser,
            "data_source": dataset.source,
            "raw_filter": result.raw_filter,
            "final_filter": result.final_filter,
            "corrections": result.corrections,
            "notes": result.notes,
            "count": len(result.results),
            "camera_ids": [str(i) for i in result.camera_ids],
            "latency_ms": round(result.latency_ms, 1),
        }
        print(json.dumps(payload, indent=2, default=str))
        return 0

    print(f"Data:        {dataset.source} ({len(dataset.df)} rows)")
    print(f"Parser:      {result.parser}")
    print(f"Query:       {result.query!r}")
    print(f"Raw filter:  {json.dumps(result.raw_filter, default=str)}")
    print(f"Corrections: {', '.join(result.corrections) or 'none'}")
    print(f"Final:       {json.dumps(result.final_filter, default=str)}")
    for note in result.notes:
        print(f"Note:        {note}")
    print(f"IDs ({len(result.results)}): {','.join(map(str, result.camera_ids))}")

    if len(result.results):
        cols = [c for c in SUMMARY_COLUMNS if c in result.results.columns]
        with pd.option_context("display.max_colwidth", 40, "display.width", 200):
            print()
            print(result.results[cols].head(args.limit).to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
