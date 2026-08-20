"""One Generate Insights call: payload → model → parsed bullets, or a user message."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

import duckdb

from src.common.messages import (
    API_ERROR,
    INVALID_RESPONSE,
    MISSING_API_KEY,
    NETWORK_ERROR,
    QUOTA_EXCEEDED,
)
from src.insights.client import (
    InsightsApiError,
    InsightsNetworkError,
    InsightsQuotaError,
    MissingApiKeyError,
    request_insights,
)
from src.insights.parse import Insight, InvalidInsightsError, parse_insights
from src.insights.payload import build_payload


@dataclass(frozen=True)
class GenerateResult:
    insights: tuple[Insight, ...] = field(default_factory=tuple)
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.error is None


def generate_insights(
    connection: duckdb.DuckDBPyConnection,
    *,
    api_key: str | None = None,
    complete=None,
) -> GenerateResult:
    """Never raises for specified OpenAI failure cases; returns ``error`` copy."""
    key = os.environ.get("OPENAI_API_KEY") if api_key is None else api_key
    if not str(key or "").strip():
        return GenerateResult(error=MISSING_API_KEY)

    try:
        payload = build_payload(connection)
        text = request_insights(payload, api_key=key, complete=complete)
        insights = parse_insights(text)
    except MissingApiKeyError:
        return GenerateResult(error=MISSING_API_KEY)
    except InsightsNetworkError:
        return GenerateResult(error=NETWORK_ERROR)
    except InsightsQuotaError:
        return GenerateResult(error=QUOTA_EXCEEDED)
    except InsightsApiError:
        return GenerateResult(error=API_ERROR)
    except InvalidInsightsError:
        return GenerateResult(error=INVALID_RESPONSE)
    return GenerateResult(insights=insights)
