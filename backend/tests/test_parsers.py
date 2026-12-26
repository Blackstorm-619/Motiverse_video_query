"""Bedrock parser: B2 (failures raise structured errors), B3 (fenced JSON), prompt safety."""

from __future__ import annotations

import anthropic
import httpx2
import pytest
from botocore.exceptions import NoCredentialsError, ProfileNotFound

from app.config import Settings
from app.errors import (
    ParserNotConfiguredError,
    ParserOutputError,
    ParserRefusedError,
    ParserTimeoutError,
    ParserUnavailableError,
    QueryError,
)
from app.parsers import BedrockParser
from app.pipeline import run_query
from app.prompts import PROMPT_COLUMNS

from .conftest import reply

REQUEST = httpx2.Request("POST", "https://bedrock-runtime.us-east-1.amazonaws.com/model/x/invoke")


def status_error(status: int) -> anthropic.APIStatusError:
    response = httpx2.Response(status, request=REQUEST)
    return anthropic.APIStatusError(f"HTTP {status}", response=response, body=None)


# --------------------------------------------------------------------------- B2


@pytest.mark.parametrize(
    ("raised", "expected", "code", "http_status"),
    [
        (anthropic.APITimeoutError(request=REQUEST), ParserTimeoutError, "llm_timeout", 504),
        (anthropic.APIConnectionError(request=REQUEST), ParserUnavailableError, "llm_unavailable", 502),
        (status_error(429), ParserUnavailableError, "llm_unavailable", 502),
        (status_error(500), ParserUnavailableError, "llm_unavailable", 502),
        (status_error(403), ParserNotConfiguredError, "llm_not_configured", 503),
        (NoCredentialsError(), ParserNotConfiguredError, "llm_not_configured", 503),
        (ProfileNotFound(profile="missing"), ParserNotConfiguredError, "llm_not_configured", 503),
    ],
)
def test_b2_llm_failure_raises_structured_error(
    df, make_bedrock, raised, expected, code, http_status
) -> None:
    parser, _ = make_bedrock(raised)
    with pytest.raises(expected) as info:
        run_query("Red light violations in heavy rain", parser, df)

    err = info.value
    assert err.code == code
    assert err.status_code == http_status
    assert err.to_dict() == {"error": {"code": code, "message": err.message}}


def test_b2_failure_never_returns_all_rows(df, make_bedrock) -> None:
    parser, _ = make_bedrock(anthropic.APIConnectionError(request=REQUEST))
    with pytest.raises(QueryError):
        run_query("Red light violations in heavy rain", parser, df)  # no result object at all


@pytest.mark.parametrize(
    ("text", "stop_reason", "expected"),
    [
        ("", "refusal", ParserRefusedError),
        ('{"metadata_filter": {"event', "max_tokens", ParserOutputError),
        ("   ", "end_turn", ParserOutputError),
        ("I cannot help with that.", "end_turn", ParserOutputError),
        ('["not", "an", "object"]', "end_turn", ParserOutputError),
        ('{"filters": {"weather": "clear"}}', "end_turn", ParserOutputError),
        ('{"metadata_filter": "weather=clear"}', "end_turn", ParserOutputError),
    ],
)
def test_b2_unusable_replies_raise(df, make_bedrock, text, stop_reason, expected) -> None:
    parser, _ = make_bedrock(text, stop_reason=stop_reason)
    with pytest.raises(expected):
        run_query("clear weather", parser, df)


def test_b2_cli_reports_error_and_exit_code(monkeypatch, capsys, settings, df) -> None:
    import json

    from app import cli

    failing = BedrockParser(settings, df, client=None)
    monkeypatch.setattr(failing, "_get_client", lambda: (_ for _ in ()).throw(NoCredentialsError()))
    monkeypatch.setattr(cli, "build_parser", lambda *a, **k: failing)

    code = cli.main(["Red light violations in heavy rain", "--json"])
    out = json.loads(capsys.readouterr().out)
    assert code == 2
    assert out["error"]["code"] == "llm_not_configured"


# --------------------------------------------------------------------------- B3


FENCED = "```json\n" + reply({"terrain": "desert", "collision_type": "jackknife"}) + "\n```"


@pytest.mark.parametrize(
    "text",
    [
        FENCED,
        "Here is the filter:\n" + FENCED,
        "Sure! " + reply({"terrain": "desert", "collision_type": "jackknife"}) + " Hope that helps.",
    ],
)
def test_b3_fenced_or_wrapped_json_still_runs_corrections(df, make_bedrock, text) -> None:
    parser, _ = make_bedrock(text)
    result = run_query("Vehicle loses traction in desert", parser, df)

    # Before the fix, a non-bare reply skipped every correction and kept collision_type.
    assert result.corrections == ["vehicle_control"]
    assert result.final_filter == {"terrain": "desert", "extra_details": "vehicle lost control"}
    assert [str(i) for i in result.camera_ids] == ["9100000012"]


# --------------------------------------------------------------------------- prompt and request


def test_prompt_allowlist_and_delimited_query(df, make_bedrock) -> None:
    parser, client = make_bedrock(reply({"weather": "clear"}))
    run_query("clear weather", parser, df)

    prompt = client.messages.calls[0]["messages"][0]["content"]
    for private in ("driver_name", "Synthetic Driver", "latitude", "longitude",
                    "event_timestamp", "camera_media_id", "9100000001"):
        assert private not in prompt
    for column in PROMPT_COLUMNS:
        assert f'"{column}"' in prompt
    assert "<user_query>\nclear weather\n</user_query>" in prompt


def test_request_uses_configured_model(df, make_bedrock) -> None:
    parser, client = make_bedrock(reply({"weather": "clear"}))
    run_query("clear weather", parser, df)

    call = client.messages.calls[0]
    assert call["model"] == "test-model"
    assert call["max_tokens"] == 16000
    assert call["output_config"] == {"effort": "medium"}


def test_client_gets_timeout_retries_and_fallback(monkeypatch, df) -> None:
    captured: dict = {}
    monkeypatch.setattr(anthropic, "AnthropicBedrock", lambda **kw: captured.update(kw) or object())
    settings = Settings(
        _env_file=None,
        aws_region="eu-west-1",
        bedrock_timeout_seconds=7,
        bedrock_max_retries=4,
        bedrock_fallback_model_id="fallback-model",
    )
    BedrockParser(settings, df)._get_client()

    assert captured["aws_region"] == "eu-west-1"
    assert captured["timeout"] == 7
    assert captured["max_retries"] == 4
    assert len(captured["middleware"]) == 1


def test_fallback_can_be_disabled(monkeypatch, df) -> None:
    captured: dict = {}
    monkeypatch.setattr(anthropic, "AnthropicBedrock", lambda **kw: captured.update(kw) or object())
    BedrockParser(Settings(_env_file=None, bedrock_fallback_model_id=""), df)._get_client()
    assert captured["middleware"] is None
