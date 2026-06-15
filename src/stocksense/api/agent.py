"""The analysis agent: calls Claude with the user-supplied API key and returns a
structured analysis.

Design notes:
- BYO-key: the user's Anthropic key is passed per request and used to construct
  a fresh client. It is never logged or persisted.
- Structured outputs (`output_config.format`) guarantee the response is valid
  JSON matching our schema, so we get the human-facing analysis AND a machine
  -readable sentiment read in a single call — the sentiment feeds the aggregate
  data product.
- We deliberately do NOT send `output_config.effort` or a `thinking` block so the
  call works across whatever current Claude model the user's key can access
  (effort 400s on some models). Default model is claude-opus-4-8.
"""
from __future__ import annotations

import json
import logging

import anthropic

from ..config import settings
from . import prompts

log = logging.getLogger("agent")

# JSON schema for the structured response. Note: structured outputs do not
# support numeric min/max, so ranges are described in the field descriptions and
# clamped client-side.
_OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "analysis_markdown": {
            "type": "string",
            "description": "The human-facing personalized analysis in Markdown.",
        },
        "sentiment_label": {
            "type": "string",
            "enum": ["bullish", "neutral", "bearish"],
            "description": "Overall directional read of the stock implied by the metrics.",
        },
        "sentiment_score": {
            "type": "number",
            "description": "Sentiment as a number from -1.0 (very bearish) to +1.0 (very bullish).",
        },
        "confidence": {
            "type": "number",
            "description": "Confidence in this read from 0.0 (low) to 1.0 (high), given the data.",
        },
        "key_risks": {
            "type": "array",
            "items": {"type": "string"},
            "description": "The most important risks for this user given their risk tolerance.",
        },
        "suggested_next_steps": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Concrete things the user should investigate before deciding.",
        },
        "data_caveats": {
            "type": "string",
            "description": "Limitations of the data used for this analysis.",
        },
    },
    "required": [
        "analysis_markdown",
        "sentiment_label",
        "sentiment_score",
        "confidence",
        "key_risks",
        "suggested_next_steps",
        "data_caveats",
    ],
    "additionalProperties": False,
}


class AgentError(Exception):
    """Raised with a user-safe message when the LLM call cannot complete."""


def _clamp(value, lo, hi, default):
    try:
        return max(lo, min(hi, float(value)))
    except (TypeError, ValueError):
        return default


def analyze(
    *,
    api_key: str,
    model: str | None,
    stock_id: str,
    metrics: list[dict],
    objective: str,
    risk_tolerance: str,
    belief_direction: str,
    belief_text: str,
    price_summary: str | None = None,
    features: list[dict] | None = None,
) -> dict:
    """Run one analysis. Returns the parsed structured response dict."""
    key = (api_key or settings.anthropic_api_key or "").strip()
    if not key:
        raise AgentError("No Anthropic API key provided.")
    model = (model or settings.default_llm_model).strip()

    belief = belief_direction if not belief_text else f"{belief_direction} — {belief_text}"
    user_prompt = prompts.build_user_prompt(
        stock_id=stock_id,
        metrics=metrics,
        objective=objective,
        risk_tolerance=risk_tolerance,
        user_belief=belief,
        price_summary=price_summary,
        features=features,
    )

    client = anthropic.Anthropic(api_key=key)
    try:
        resp = client.messages.create(
            model=model,
            max_tokens=4000,
            system=prompts.SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_prompt}],
            output_config={"format": {"type": "json_schema", "schema": _OUTPUT_SCHEMA}},
        )
    except anthropic.AuthenticationError:
        raise AgentError("The Anthropic API key was rejected (authentication failed).")
    except anthropic.PermissionDeniedError:
        raise AgentError(f"This key does not have access to the model '{model}'.")
    except anthropic.NotFoundError:
        raise AgentError(f"Unknown model '{model}'.")
    except anthropic.RateLimitError:
        raise AgentError("Anthropic rate limit hit — please retry in a moment.")
    except anthropic.APIError as exc:
        raise AgentError(f"Anthropic API error: {getattr(exc, 'message', str(exc))}")

    if resp.stop_reason == "refusal":
        raise AgentError("The model declined to answer this request.")

    text = next((b.text for b in resp.content if b.type == "text"), None)
    if not text:
        raise AgentError("The model returned no text output.")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise AgentError(f"Could not parse the model's response as JSON: {exc}")

    # Normalize / clamp the structured fields.
    data["sentiment_score"] = _clamp(data.get("sentiment_score"), -1.0, 1.0, 0.0)
    data["confidence"] = _clamp(data.get("confidence"), 0.0, 1.0, 0.5)
    if data.get("sentiment_label") not in {"bullish", "neutral", "bearish"}:
        data["sentiment_label"] = "neutral"
    data["model"] = model
    return data
