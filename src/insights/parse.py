"""Parse gpt-4o-mini JSON into typed insights. Never call the network."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

REQUIRED_TYPES = frozenset({"trend", "anomaly", "correlation"})
_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE | re.DOTALL)


class InvalidInsightsError(ValueError):
    """Model output was empty, not JSON, or missing required insight types."""


@dataclass(frozen=True)
class Insight:
    type: str
    title: str
    explanation: str


def parse_insights(text: str | None) -> tuple[Insight, ...]:
    """Return at least one trend, anomaly, and correlation, or raise."""
    if text is None or not str(text).strip():
        raise InvalidInsightsError("empty model response")

    payload = _load_json(str(text))
    raw = payload.get("insights")
    if not isinstance(raw, list) or not raw:
        raise InvalidInsightsError("missing insights list")

    insights: list[Insight] = []
    for item in raw:
        if not isinstance(item, dict):
            raise InvalidInsightsError("insight is not an object")
        kind = str(item.get("type") or "").strip().lower()
        title = str(item.get("title") or "").strip()
        explanation = str(item.get("explanation") or "").strip()
        if kind not in REQUIRED_TYPES or not title or not explanation:
            raise InvalidInsightsError("insight missing type, title, or explanation")
        insights.append(Insight(type=kind, title=title, explanation=explanation))

    present = {item.type for item in insights}
    if not REQUIRED_TYPES <= present:
        raise InvalidInsightsError("response must include trend, anomaly, and correlation")
    return tuple(insights)


def _load_json(text: str) -> dict:
    stripped = _FENCE.sub("", text.strip()).strip()
    try:
        parsed = json.loads(stripped)
    except json.JSONDecodeError as exc:
        raise InvalidInsightsError("response is not JSON") from exc
    if not isinstance(parsed, dict):
        raise InvalidInsightsError("response JSON is not an object")
    return parsed
