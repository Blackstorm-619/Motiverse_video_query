"""Turn a natural-language query into a raw metadata filter.

Two implementations share the ``QueryParser`` interface:

* ``BedrockParser`` asks Claude on Amazon Bedrock (the hackathon approach).
* ``StubParser`` is a deterministic keyword heuristic over the dataset's own values.
  It needs no network or credentials and exists for tests and offline demos;
  it is not meant to match the LLM's accuracy.

Parsers return the *raw* filter. Domain corrections are applied afterwards by the pipeline.
"""

from __future__ import annotations

import ast
import json
import logging
import re
from dataclasses import dataclass
from typing import Any, Protocol

import pandas as pd

from .config import Settings
from .errors import (
    ParserNotConfiguredError,
    ParserOutputError,
    ParserRefusedError,
    ParserTimeoutError,
    ParserUnavailableError,
)
from .prompts import build_prompt, column_values_for_llm
from .schema import extract_json_object

logger = logging.getLogger(__name__)


@dataclass
class ParseResult:
    """What a parser produced for one query (before validation and corrections)."""

    metadata_filter: Any
    raw_text: str | None = None


class QueryParser(Protocol):
    """Anything that can turn a query into a raw metadata filter.

    ``parse`` either returns a result or raises a ``QueryError`` subclass; it never
    returns an empty filter to signal failure (an empty filter matches every row).
    """

    name: str

    def parse(self, query: str) -> ParseResult: ...


# --------------------------------------------------------------------------- Bedrock


class BedrockParser:
    """Claude on Amazon Bedrock, through the Anthropic SDK's Bedrock client."""

    name = "bedrock"

    def __init__(self, settings: Settings, df: pd.DataFrame, client: Any = None) -> None:
        """``client`` may be injected (tests); otherwise one is created on first use."""
        self._settings = settings
        self._column_values = column_values_for_llm(df, settings.llm_unique_values_per_column)
        self._client: Any = client

    def _get_client(self) -> Any:
        if self._client is None:
            import anthropic  # imported lazily so the stub path never needs it

            middleware = []
            if self._settings.bedrock_fallback_model_id:
                middleware.append(
                    anthropic.BetaRefusalFallbackMiddleware(
                        [{"model": self._settings.bedrock_fallback_model_id}]
                    )
                )
            # AWS credentials are resolved by the standard AWS chain.
            self._client = anthropic.AnthropicBedrock(
                aws_region=self._settings.aws_region,
                timeout=self._settings.bedrock_timeout_seconds,
                max_retries=self._settings.bedrock_max_retries,
                middleware=middleware or None,
            )
        return self._client

    def _call_model(self, prompt: str) -> str:
        """Send the prompt; return the reply text or raise a ``QueryError`` subclass."""
        import anthropic
        from botocore.exceptions import BotoCoreError

        try:
            client = self._get_client()
            # One state per request: each query is its own one-turn conversation.
            with anthropic.BetaFallbackState():
                response = client.beta.messages.create(
                    model=self._settings.bedrock_model_id,
                    max_tokens=self._settings.bedrock_max_tokens,
                    output_config={"effort": self._settings.bedrock_effort},
                    messages=[{"role": "user", "content": prompt}],
                )
        except anthropic.APITimeoutError as e:
            logger.error("Bedrock call timed out: %s", e)
            raise ParserTimeoutError("The language model did not respond in time.") from e
        except anthropic.APIConnectionError as e:
            logger.error("Could not reach Bedrock: %s", e)
            raise ParserUnavailableError("Could not reach the language model.") from e
        except anthropic.APIStatusError as e:
            logger.error("Bedrock returned HTTP %s: %s", e.status_code, e)
            if e.status_code in (401, 403):
                raise ParserNotConfiguredError(
                    "AWS credentials were rejected for the configured Bedrock model."
                ) from e
            raise ParserUnavailableError(
                f"The language model returned an error (HTTP {e.status_code})."
            ) from e
        except BotoCoreError as e:  # missing credentials, unknown profile, bad region
            logger.error("AWS configuration problem: %s", e)
            raise ParserNotConfiguredError(
                "AWS credentials for Bedrock are missing or invalid."
            ) from e

        if response.stop_reason == "refusal":
            raise ParserRefusedError("The language model declined this query.")
        if response.stop_reason == "max_tokens":
            raise ParserOutputError("The language model's reply was cut off.")
        text = "".join(block.text for block in response.content if block.type == "text")
        if not text.strip():
            raise ParserOutputError("The language model returned no text.")
        return text

    def parse(self, query: str) -> ParseResult:
        claude_response = self._call_model(build_prompt(query, self._column_values))
        result = extract_json_object(claude_response)
        if "metadata_filter" not in result:
            logger.warning("Model reply has no metadata_filter: %s", claude_response)
            raise ParserOutputError("The language model's reply had no metadata_filter.")
        return ParseResult(result["metadata_filter"], raw_text=claude_response)


# --------------------------------------------------------------------------- Stub

# Columns the stub matches against, in priority order. A phrase used by one column
# is not reused by a later one (so "clear weather" does not also set visibility).
STUB_COLUMNS = [
    "event_type",
    "collision_type",
    "weather",
    "terrain",
    "road_surface",
    "road_signs",
    "location",
    "road_type",
    "visibility",
]

COLLISION_SYNONYMS = re.compile(r"\b(collisions?|crash(es)?|accidents?)\b")

COLORS = {
    "black", "white", "silver", "gray", "grey", "red", "blue", "green",
    "yellow", "orange", "brown", "gold", "beige", "tan", "maroon", "purple",
}

NEGATION_RE = re.compile(
    r"\b(?:but\s+)?(?:exclude|excluding|except|without(?:\s+hitting)?|"
    r"(?:did\s+not|didn't|never|not)\s+hit)\s+(?:any\s+|the\s+|a\s+|an\s+)?"
    r"(?P<target>[a-z][a-z\- ]*?)(?=$|[,.;!?]|\s+(?:and|in|on|with|during|near|at)\b)"
)


def _atomic_values(series: pd.Series) -> set[str]:
    """Unique values of a column, with list-literal cells ("['a', 'b']") split into items."""
    values: set[str] = set()
    for cell in series.dropna().astype(str):
        text = cell.strip()
        items: list[Any] = [text]
        if text.startswith("[") and text.endswith("]"):
            try:
                parsed = ast.literal_eval(text)
                if isinstance(parsed, list):
                    items = parsed
            except (ValueError, SyntaxError):
                pass
        values.update(str(item).strip() for item in items if str(item).strip())
    return values


class StubParser:
    """Offline keyword parser. Deterministic; built from the values present in the dataset."""

    name = "stub"

    def __init__(self, df: pd.DataFrame) -> None:
        self._vocab: dict[str, list[str]] = {}
        for col in STUB_COLUMNS:
            if col in df.columns:
                values = [v for v in _atomic_values(df[col]) if len(v) >= 3]
                self._vocab[col] = sorted(values, key=len, reverse=True)  # longest first
        self._vehicles = (
            sorted(_atomic_values(df["vehicles_seen_with_color"]))
            if "vehicles_seen_with_color" in df.columns
            else []
        )
        self._has_collision = any(v.lower() == "collision" for v in self._vocab.get("event_type", []))

    def parse(self, query: str) -> ParseResult:
        text = query.lower()
        metadata_filter: dict[str, Any] = {}

        # Exclusions first, so excluded words are not matched as positive filters.
        for match in NEGATION_RE.finditer(text):
            target = match.group("target").strip()
            words = target.split()
            if words and words[0] in COLORS:
                excluded = [v for v in self._vehicles if words[0] in v.lower()]
                if excluded:
                    metadata_filter["vehicles_seen_with_color"] = {"not": excluded}
            elif target:
                metadata_filter["objects_hit"] = {"$ne": target}
        text = NEGATION_RE.sub(" ", text)

        for col, values in self._vocab.items():
            for value in values:
                pattern = r"\b" + re.escape(value.lower())
                if re.search(pattern, text):
                    metadata_filter[col] = value
                    text = re.sub(pattern, " ", text)
                    break

        if "event_type" not in metadata_filter and self._has_collision:
            if "collision_type" in metadata_filter or COLLISION_SYNONYMS.search(text):
                metadata_filter["event_type"] = "collision"

        return ParseResult(metadata_filter, raw_text=json.dumps({"metadata_filter": metadata_filter}))


def build_parser(settings: Settings, df: pd.DataFrame, name: str | None = None) -> QueryParser:
    """Create the parser named by ``name`` (or ``settings.query_parser``)."""
    chosen = name or settings.query_parser
    if chosen == "bedrock":
        return BedrockParser(settings, df)
    if chosen == "stub":
        return StubParser(df)
    raise ValueError(f"Unknown query parser: {chosen!r} (expected 'stub' or 'bedrock')")
