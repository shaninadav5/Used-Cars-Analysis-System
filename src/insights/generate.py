"""One Generate Insights call: payload → model → parsed bullets, or a user message."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

import duckdb

from src.common.messages import (
    API_ERROR,
    INVALID_ARGUMENT,
    INVALID_RESPONSE,
    MISSING_API_KEY,
    MODEL_NOT_FOUND,
    NETWORK_ERROR,
    PERMISSION_DENIED,
    QUOTA_EXCEEDED,
)
from src.insights.client import (
    InsightsApiError,
    InsightsInvalidArgumentError,
    InsightsModelNotFoundError,
    InsightsNetworkError,
    InsightsPermissionError,
    InsightsQuotaError,
    MissingApiKeyError,
    request_insights,
)
from src.insights.parse import Insight, InvalidInsightsError, parse_insights
from src.insights.payload import build_payload

SIMULATE_ENV = "UC_SIMULATE_INSIGHTS_ERROR"
_SIMULATED_ERRORS = {
    "network": NETWORK_ERROR,
    "missing": MISSING_API_KEY,
    "missing_key": MISSING_API_KEY,
    "invalid": INVALID_RESPONSE,
    "invalid_response": INVALID_RESPONSE,
}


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
    """Never raises for specified Gemini failure cases; returns ``error`` copy."""
    simulated = _simulated_error()
    if simulated is not None:
        return GenerateResult(error=simulated)

    if api_key is None:
        key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    else:
        key = api_key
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
    except InsightsInvalidArgumentError:
        return GenerateResult(error=INVALID_ARGUMENT)
    except InsightsPermissionError:
        return GenerateResult(error=PERMISSION_DENIED)
    except InsightsModelNotFoundError:
        return GenerateResult(error=MODEL_NOT_FOUND)
    except InsightsApiError:
        return GenerateResult(error=API_ERROR)
    except InvalidInsightsError:
        return GenerateResult(error=INVALID_RESPONSE)
    return GenerateResult(insights=insights)


def _simulated_error() -> str | None:
    kind = os.environ.get(SIMULATE_ENV, "").strip().lower()
    return _SIMULATED_ERRORS.get(kind)
