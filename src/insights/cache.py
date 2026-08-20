"""Last successful insights, so a demo can skip a second paid API call."""

from __future__ import annotations

import json
from pathlib import Path

from src.common.paths import last_insights_path
from src.insights.parse import Insight, InvalidInsightsError, parse_insights


def save_insights(insights: tuple[Insight, ...], path: Path | None = None) -> Path:
    """Write the last successful Generate Insights result. Never writes the API key."""
    target = Path(path) if path is not None else last_insights_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "insights": [
            {"type": item.type, "title": item.title, "explanation": item.explanation}
            for item in insights
        ]
    }
    target.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return target


def load_insights(path: Path | None = None) -> tuple[Insight, ...] | None:
    """Return cached insights, or None if missing/invalid."""
    target = Path(path) if path is not None else last_insights_path()
    if not target.is_file():
        return None
    try:
        return parse_insights(target.read_text(encoding="utf-8"))
    except (OSError, InvalidInsightsError, UnicodeError):
        return None
