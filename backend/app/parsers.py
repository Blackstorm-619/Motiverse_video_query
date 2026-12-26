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
from .prompts import build_prompt, column_values_for_llm

logger = logging.getLogger(__name__)


@dataclass
class ParseResult:
    """What a parser produced for one query."""

    metadata_filter: dict[str, Any]
    # False when the model's reply was not pure JSON and the object had to be cut out of it.
    strict_json: bool = True
    # Set when parsing failed; the filter is then empty.
    error: str | None = None
    raw_text: str | None = None


class QueryParser(Protocol):
    """Anything that can turn a query into a raw metadata filter."""

    name: str

    def parse(self, query: str) -> ParseResult: ...


# --------------------------------------------------------------------------- Bedrock


class BedrockParser:
    """Claude on Amazon Bedrock, through the Anthropic SDK's Bedrock client."""

    name = "bedrock"

    def __init__(self, settings: Settings, df: pd.DataFrame) -> None:
        self._settings = settings
        self._column_values = column_values_for_llm(df, settings.llm_unique_values_per_column)
        self._client: Any = None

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
                aws_region=self._settings.aws_region, middleware=middleware or None
            )
        return self._client

    def _call_model(self, prompt: str) -> str:
        import anthropic

        client = self._get_client()
        # One state per request: each query is its own one-turn conversation.
        with anthropic.BetaFallbackState():
            response = client.beta.messages.create(
                model=self._settings.bedrock_model_id,
                max_tokens=self._settings.bedrock_max_tokens,
                output_config={"effort": self._settings.bedrock_effort},
                messages=[{"role": "user", "content": prompt}],
            )
        return "".join(block.text for block in response.content if block.type == "text")

    def parse(self, query: str) -> ParseResult:
        try:
            claude_response = self._call_model(build_prompt(query, self._column_values))
            try:
                result = json.loads(claude_response)
                return ParseResult(result.get("metadata_filter", {}), raw_text=claude_response)
            except json.JSONDecodeError:
                json_match = re.search(r"\{.*\}", claude_response, re.DOTALL)
                if json_match:
                    result = json.loads(json_match.group())
                    return ParseResult(
                        result.get("metadata_filter", {}),
                        strict_json=False,
                        raw_text=claude_response,
                    )
                logger.warning("Could not parse Claude response: %s", claude_response)
                return ParseResult({}, error="unparseable model response", raw_text=claude_response)
        except Exception as e:
            # KNOWN BUG B2 (fix in milestone 3): the error is swallowed and the empty
            # filter then matches every row.
            logger.error("Error calling Bedrock: %s", e)
            return ParseResult({}, error=str(e))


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
