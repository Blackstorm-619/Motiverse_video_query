"""HTTP API tests: stub parser on the synthetic sample, fake Bedrock client for failures."""

from __future__ import annotations

from collections.abc import Iterator

import anthropic
import httpx2
import pytest
from botocore.exceptions import NoCredentialsError
from fastapi.testclient import TestClient

from app.config import Settings
from app.examples import EXAMPLE_QUERIES
from app.main import create_app
from app.parsers import BedrockParser

from .conftest import FakeClient, reply

PRIVATE_FIELDS = {"driver_name", "latitude", "longitude"}


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as test_client:  # "with" runs startup
        yield test_client


def use_fake_bedrock(client: TestClient, settings: Settings, outcome, stop_reason="end_turn") -> None:
    app = client.app
    app.state.parser = BedrockParser(
        settings, app.state.dataset.df, client=FakeClient(outcome, stop_reason)
    )


# --------------------------------------------------------------------------- health / examples


def test_health(client: TestClient) -> None:
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["parser"] == "stub"
    assert body["model"] is None
    assert body["data_rows"] == 30
    assert body["max_query_chars"] == 300
    assert body["data_source"].startswith("synthetic sample")


def test_examples_all_return_results(client: TestClient) -> None:
    r = client.get("/api/examples")
    assert r.status_code == 200
    examples = r.json()
    assert [e["query"] for e in examples] == [e["query"] for e in EXAMPLE_QUERIES]
    for example in examples:  # every demo button must show something on the sample data
        q = client.post("/api/query", json={"query": example["query"]})
        assert q.status_code == 200, example
        assert q.json()["count"] > 0, example


# --------------------------------------------------------------------------- query


def test_query_readme_example(client: TestClient) -> None:
    r = client.post("/api/query", json={"query": "Vehicle loses traction in desert with clear weather"})
    assert r.status_code == 200
    body = r.json()
    assert body["parser"] == "stub"
    assert body["raw_filter"] == {"weather": "clear", "terrain": "desert"}
    assert body["final_filter"]["extra_details"] == "vehicle lost control"
    assert body["corrections"] == [
        {
            "rule": "vehicle_control",
            "description": "Loss of traction/control mapped to extra_details, not collision or surface",
        }
    ]
    assert body["count"] == body["returned"] == 1
    assert body["total_rows"] == 30
    row = body["results"][0]
    assert row["camera_media_id"] == "9100000012"
    assert row["terrain"] == ["desert"]  # list literal decoded to an array
    assert row["collision_type"] is None  # NaN serialised as null
    assert row["vehicle_year"] == 2021


def test_results_never_expose_private_fields(client: TestClient) -> None:
    r = client.post("/api/query", json={"query": "collisions", "limit": 200})
    rows = r.json()["results"]
    assert rows
    for row in rows:
        assert PRIVATE_FIELDS.isdisjoint(row)


def test_limit_caps_rows_but_not_count(client: TestClient) -> None:
    body = client.post("/api/query", json={"query": "collisions", "limit": 3}).json()
    assert body["count"] == 11
    assert body["returned"] == 3
    assert len(body["results"]) == 3


def test_limit_capped_by_settings(settings: Settings) -> None:
    capped = settings.model_copy(update={"max_result_rows": 2})
    with TestClient(create_app(capped)) as c:
        body = c.post("/api/query", json={"query": "collisions", "limit": 100}).json()
    assert body["returned"] == 2


def test_zero_results_is_200(client: TestClient) -> None:
    r = client.post("/api/query", json={"query": "jackknife collisions in heavy rain"})
    assert r.status_code == 200
    assert r.json()["count"] == 0
    assert r.json()["results"] == []


# --------------------------------------------------------------------------- client errors


@pytest.mark.parametrize(
    ("payload", "status", "code"),
    [
        ({"query": ""}, 400, "invalid_query"),
        ({"query": "   "}, 400, "invalid_query"),
        ({"query": "x" * 301}, 400, "invalid_query"),
        ({"query": "x" * 2001}, 422, "invalid_request"),
        ({}, 422, "invalid_request"),
        ({"query": 42}, 422, "invalid_request"),
        ({"query": "collisions", "limit": 0}, 422, "invalid_request"),
    ],
)
def test_bad_requests(client: TestClient, payload, status, code) -> None:
    r = client.post("/api/query", json=payload)
    assert r.status_code == status
    assert r.json()["error"]["code"] == code
    assert r.json()["error"]["message"]


# --------------------------------------------------------------------------- LLM failures (B2 over HTTP)

REQUEST = httpx2.Request("POST", "https://bedrock-runtime.us-east-1.amazonaws.com/")


@pytest.mark.parametrize(
    ("outcome", "stop_reason", "status", "code"),
    [
        (anthropic.APITimeoutError(request=REQUEST), "end_turn", 504, "llm_timeout"),
        (anthropic.APIConnectionError(request=REQUEST), "end_turn", 502, "llm_unavailable"),
        (NoCredentialsError(), "end_turn", 503, "llm_not_configured"),
        ("", "refusal", 502, "llm_refused"),
        ("not json", "end_turn", 502, "llm_bad_output"),
    ],
)
def test_llm_failures_map_to_5xx(client, settings, outcome, stop_reason, status, code) -> None:
    use_fake_bedrock(client, settings, outcome, stop_reason)
    r = client.post("/api/query", json={"query": "Red light violations in heavy rain"})
    assert r.status_code == status
    assert r.json() == {"error": {"code": code, "message": r.json()["error"]["message"]}}
    assert "results" not in r.json()


def test_bedrock_success_over_http(client, settings) -> None:
    use_fake_bedrock(
        client,
        settings,
        "```json\n" + reply({"event_type": "red light violation", "weather": "heavy rain"}) + "\n```",
    )
    body = client.post("/api/query", json={"query": "Red light violations in heavy rain"}).json()
    assert body["parser"] == "bedrock"
    assert [r["camera_media_id"] for r in body["results"]] == ["9100000015", "9100000017"]


def test_health_reports_bedrock_model(settings: Settings) -> None:
    with TestClient(create_app(settings.model_copy(update={"query_parser": "bedrock"}))) as c:
        body = c.get("/api/health").json()
    assert body["parser"] == "bedrock"
    assert body["model"] == "test-model"


# --------------------------------------------------------------------------- CORS


def test_cors_allows_dev_frontend(client: TestClient) -> None:
    r = client.options(
        "/api/query",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST"},
    )
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_cors_rejects_other_origins(client: TestClient) -> None:
    r = client.options(
        "/api/query",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"},
    )
    assert "access-control-allow-origin" not in r.headers
