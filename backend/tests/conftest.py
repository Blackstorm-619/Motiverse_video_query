"""Shared fixtures: the synthetic dataset, isolated settings, and a fake Bedrock client."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

import pandas as pd
import pytest

from app.config import SAMPLE_DATA_PATH, Settings
from app.parsers import BedrockParser


@pytest.fixture(scope="session")
def df() -> pd.DataFrame:
    return pd.read_csv(SAMPLE_DATA_PATH, sep="\t")


@pytest.fixture
def settings() -> Settings:
    # Ignore any developer .env so tests are reproducible.
    return Settings(_env_file=None, query_parser="stub", bedrock_model_id="test-model")


class FakeMessages:
    """Stands in for ``client.beta.messages``: returns a canned reply or raises."""

    def __init__(self, outcome: Any, stop_reason: str = "end_turn") -> None:
        self.outcome = outcome
        self.stop_reason = stop_reason
        self.calls: list[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if isinstance(self.outcome, BaseException):
            raise self.outcome
        blocks = [
            SimpleNamespace(type="thinking", thinking=""),  # current models send thinking first
            SimpleNamespace(type="text", text=self.outcome),
        ]
        return SimpleNamespace(content=blocks, stop_reason=self.stop_reason)


class FakeClient:
    def __init__(self, outcome: Any, stop_reason: str = "end_turn") -> None:
        self.messages = FakeMessages(outcome, stop_reason)
        self.beta = SimpleNamespace(messages=self.messages)


def reply(metadata_filter: dict[str, Any]) -> str:
    """A model reply in the format the prompt asks for."""
    return json.dumps({"metadata_filter": metadata_filter})


@pytest.fixture
def make_bedrock(settings: Settings, df: pd.DataFrame):
    """Build a BedrockParser whose client returns ``outcome`` (text) or raises it (exception)."""

    def _make(outcome: Any, stop_reason: str = "end_turn") -> tuple[BedrockParser, FakeClient]:
        client = FakeClient(outcome, stop_reason)
        return BedrockParser(settings, df, client=client), client

    return _make
