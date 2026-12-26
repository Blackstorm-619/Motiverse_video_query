"""HTTP API.

Endpoints:
    GET  /api/health    service status, dataset size and source, active parser
    GET  /api/examples  example queries for the UI
    POST /api/query     run a natural-language query

Run with ``video-query-api`` or ``uvicorn app.main:app --reload``.
"""

from __future__ import annotations

import ast
import logging
import math
import time
from contextlib import asynccontextmanager
from importlib.metadata import PackageNotFoundError, version
from typing import Any, AsyncIterator

import pandas as pd
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .config import Settings, get_settings
from .corrections import RULE_DESCRIPTIONS
from .data import load_dataset
from .errors import QueryError
from .examples import EXAMPLE_QUERIES
from .parsers import build_parser
from .pipeline import run_query

logger = logging.getLogger("app.api")

# Columns returned to clients. Driver names and GPS coordinates are never exposed.
RESULT_COLUMNS = (
    "camera_media_id",
    "event_timestamp",
    "vehicle_name",
    "vehicle_year",
    "city",
    "state",
    "street_name",
    "event_type",
    "collision_type",
    "objects_seen",
    "objects_hit",
    "road_type",
    "weather",
    "visibility",
    "road_surface",
    "road_signs",
    "road_markings",
    "vehicles_seen_with_color",
    "location",
    "terrain",
    "extra_details",
)

try:
    APP_VERSION = version("motiverse-video-query")
except PackageNotFoundError:  # running from a source checkout without install
    APP_VERSION = "0.0.0"


# --------------------------------------------------------------------------- schemas


class QueryRequest(BaseModel):
    # Hard upper bound on the body; the configurable limit (MAX_QUERY_CHARS) is checked later.
    query: str = Field(..., max_length=2000, examples=[EXAMPLE_QUERIES[0]["query"]])
    limit: int = Field(50, ge=1, description="Most rows to return (capped by MAX_RESULT_ROWS).")


class Correction(BaseModel):
    rule: str
    description: str


class QueryResponse(BaseModel):
    query: str
    parser: str
    raw_filter: Any = Field(description="The parser's output, before validation and corrections.")
    final_filter: dict[str, Any] = Field(description="The filter that was applied.")
    corrections: list[Correction]
    notes: list[str]
    count: int = Field(description="Number of matching rows.")
    returned: int = Field(description="Number of rows in `results` (at most `limit`).")
    total_rows: int
    latency_ms: float
    results: list[dict[str, Any]]


class HealthResponse(BaseModel):
    status: str
    version: str
    parser: str
    model: str | None
    data_source: str
    data_rows: int
    max_query_chars: int


class Example(BaseModel):
    query: str
    highlights: str


class ErrorBody(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorBody


# --------------------------------------------------------------------------- serialisation


def _cell(value: Any) -> Any:
    """JSON-friendly cell: NaN to null, list literals to arrays, numpy scalars to Python."""
    if value is None:
        return None
    if hasattr(value, "item"):  # numpy scalar
        value = value.item()
    if isinstance(value, float) and math.isnan(value):
        return None
    if isinstance(value, str):
        text = value.strip()
        if text.startswith("[") and text.endswith("]"):
            try:
                parsed = ast.literal_eval(text)
                if isinstance(parsed, list):
                    return [str(item) for item in parsed]
            except (ValueError, SyntaxError):
                pass
    return value


def serialize_rows(rows: pd.DataFrame) -> list[dict[str, Any]]:
    columns = [c for c in RESULT_COLUMNS if c in rows.columns]
    out = []
    for record in rows[columns].to_dict("records"):
        row = {key: _cell(val) for key, val in record.items()}
        if row.get("camera_media_id") is not None:
            row["camera_media_id"] = str(row["camera_media_id"])  # avoid JS integer rounding
        year = row.get("vehicle_year")
        if isinstance(year, float) and year.is_integer():
            row["vehicle_year"] = int(year)  # pandas reads the column as float (2021.0)
        out.append(row)
    return out


# --------------------------------------------------------------------------- app


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the API. The dataset and parser are loaded once, at startup."""
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        dataset = load_dataset(settings)
        app.state.dataset = dataset
        app.state.parser = build_parser(settings, dataset.df)
        logger.info(
            "Ready: %d rows from %s, parser=%s", len(dataset.df), dataset.source, settings.query_parser
        )
        yield

    app = FastAPI(
        title="MotiveVerse Video Query API",
        version=APP_VERSION,
        description="Natural-language search over dashcam video metadata.",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    @app.exception_handler(QueryError)
    async def query_error_handler(_request: Request, exc: QueryError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.to_dict())

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
        first = exc.errors()[0] if exc.errors() else {}
        where = ".".join(str(p) for p in first.get("loc", ()) if p != "body")
        message = f"{where}: {first.get('msg', 'invalid request')}" if where else "Invalid request body."
        return JSONResponse(
            status_code=422, content={"error": {"code": "invalid_request", "message": message}}
        )

    @app.get("/api/health", response_model=HealthResponse)
    def health(request: Request) -> HealthResponse:
        dataset = request.app.state.dataset
        return HealthResponse(
            status="ok",
            version=APP_VERSION,
            parser=request.app.state.parser.name,
            model=settings.bedrock_model_id if request.app.state.parser.name == "bedrock" else None,
            data_source=dataset.source,
            data_rows=len(dataset.df),
            max_query_chars=settings.max_query_chars,
        )

    @app.get("/api/examples", response_model=list[Example])
    def examples() -> list[dict[str, str]]:
        return EXAMPLE_QUERIES

    # A plain ``def`` so FastAPI runs it in a worker thread: the LLM call blocks.
    @app.post(
        "/api/query",
        response_model=QueryResponse,
        responses={
            400: {"model": ErrorResponse, "description": "Invalid query"},
            422: {"model": ErrorResponse, "description": "Malformed request body"},
            502: {"model": ErrorResponse, "description": "Language model failed or refused"},
            503: {"model": ErrorResponse, "description": "Language model not configured"},
            504: {"model": ErrorResponse, "description": "Language model timed out"},
        },
    )
    def query(body: QueryRequest, request: Request) -> QueryResponse:
        dataset = request.app.state.dataset
        started = time.perf_counter()
        try:
            result = run_query(
                body.query, request.app.state.parser, dataset.df, settings.max_query_chars
            )
        except QueryError as e:
            logger.warning("Query failed [%s]: %s", e.code, e.message)
            raise

        limit = min(body.limit, settings.max_result_rows)
        response = QueryResponse(
            query=result.query,
            parser=result.parser,
            raw_filter=result.raw_filter,
            final_filter=result.final_filter,
            corrections=[
                Correction(rule=name, description=RULE_DESCRIPTIONS.get(name, name))
                for name in result.corrections
            ],
            notes=result.notes,
            count=len(result.results),
            returned=min(limit, len(result.results)),
            total_rows=len(dataset.df),
            latency_ms=round((time.perf_counter() - started) * 1000, 1),
            results=serialize_rows(result.results.head(limit)),
        )
        logger.info(
            "Query ok: parser=%s count=%d corrections=%s latency_ms=%.1f",
            response.parser,
            response.count,
            result.corrections,
            response.latency_ms,
        )
        return response

    return app


def serve() -> None:
    """Console entry point: ``video-query-api``."""
    import uvicorn

    settings = get_settings()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    uvicorn.run(create_app(settings), host=settings.api_host, port=settings.api_port)


app = create_app()
