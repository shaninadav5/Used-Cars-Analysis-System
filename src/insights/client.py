"""OpenAI gpt-4o-mini wrapper. Tests inject ``complete`` and never hit the network."""

from __future__ import annotations

import json
from typing import Any, Callable

MODEL = "gpt-4o-mini"
TIMEOUT_SECONDS = 30
MAX_RETRIES = 0

SYSTEM_PROMPT = (
    "You analyze aggregated used-car listing statistics. "
    "Reply with JSON only, matching "
    '{"insights":[{"type":"trend"|"anomaly"|"correlation",'
    '"title":"string","explanation":"string"}]}. '
    "Include at least one insight of each type. "
    "Use only facts supported by the payload. Do not invent raw listings."
)

CompleteFn = Callable[..., str]


class MissingApiKeyError(Exception):
    """OPENAI_API_KEY is unset or blank."""


class InsightsNetworkError(Exception):
    """Timeout or connection failure talking to OpenAI."""


class InsightsQuotaError(Exception):
    """HTTP 429 / insufficient quota."""


class InsightsApiError(Exception):
    """Other OpenAI HTTP errors that must not become a traceback."""


def request_insights(
    payload: dict[str, Any],
    *,
    api_key: str | None,
    complete: CompleteFn | None = None,
) -> str:
    """Send the stats JSON and return the model text (unparsed)."""
    key = (api_key or "").strip()
    if not key:
        raise MissingApiKeyError
    sender = _openai_complete if complete is None else complete
    try:
        return sender(json.dumps(payload), api_key=key)
    except (
        MissingApiKeyError,
        InsightsNetworkError,
        InsightsQuotaError,
        InsightsApiError,
    ):
        raise
    except Exception as exc:
        if _is_quota_failure(exc):
            raise InsightsQuotaError from exc
        if _is_auth_failure(exc):
            raise MissingApiKeyError from exc
        if _is_network_failure(exc):
            raise InsightsNetworkError from exc
        if _is_api_status_failure(exc):
            raise InsightsApiError from exc
        raise


def _openai_complete(payload_json: str, *, api_key: str) -> str:
    from openai import OpenAI

    client = OpenAI(
        api_key=api_key, timeout=TIMEOUT_SECONDS, max_retries=MAX_RETRIES
    )
    response = client.chat.completions.create(
        model=MODEL,
        temperature=0.2,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": payload_json},
        ],
    )
    content = response.choices[0].message.content
    return content or ""


def _is_network_failure(exc: BaseException) -> bool:
    try:
        from openai import APIConnectionError, APITimeoutError
    except ImportError:
        APIConnectionError = APITimeoutError = ()  # type: ignore[misc, assignment]
    if isinstance(exc, (APIConnectionError, APITimeoutError, TimeoutError, ConnectionError)):
        return True
    name = type(exc).__name__.lower()
    return "timeout" in name or "connection" in name


def _is_quota_failure(exc: BaseException) -> bool:
    try:
        from openai import RateLimitError
    except ImportError:
        RateLimitError = ()  # type: ignore[misc, assignment]
    if isinstance(exc, RateLimitError):
        return True
    name = type(exc).__name__.lower()
    text = str(exc).lower()
    return "ratelimit" in name or "insufficient_quota" in text or "429" in text


def _is_auth_failure(exc: BaseException) -> bool:
    try:
        from openai import AuthenticationError, PermissionDeniedError
    except ImportError:
        AuthenticationError = PermissionDeniedError = ()  # type: ignore[misc, assignment]
    if isinstance(exc, (AuthenticationError, PermissionDeniedError)):
        return True
    name = type(exc).__name__.lower()
    return "authentication" in name or "permissiondenied" in name


def _is_api_status_failure(exc: BaseException) -> bool:
    try:
        from openai import APIStatusError, APIError
    except ImportError:
        APIStatusError = APIError = ()  # type: ignore[misc, assignment]
    if isinstance(exc, (APIStatusError, APIError)):
        return True
    name = type(exc).__name__.lower()
    return name.startswith("api") or "status" in name
