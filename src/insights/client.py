"""Gemini API wrapper. Tests inject ``complete`` and never hit the network."""

from __future__ import annotations

import json
from typing import Any, Callable

MODEL = "gemini-3.6-flash"
TIMEOUT_SECONDS = 30
MAX_RETRIES = 0
API_KEY_ENV = "GEMINI_API_KEY"
API_KEY_ENV_ALT = "GOOGLE_API_KEY"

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
    """GEMINI_API_KEY is unset or blank."""


class InsightsNetworkError(Exception):
    """Timeout or connection failure talking to Gemini."""


class InsightsQuotaError(Exception):
    """HTTP 429 / resource exhausted / free-tier quota."""


class InsightsApiError(Exception):
    """Other Gemini HTTP errors that must not become a traceback."""


class InsightsInvalidArgumentError(Exception):
    """HTTP 400 INVALID_ARGUMENT (not an invalid API key)."""


class InsightsPermissionError(Exception):
    """HTTP 403 PERMISSION_DENIED."""


class InsightsModelNotFoundError(Exception):
    """HTTP 404 NOT_FOUND — retired or unknown model."""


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
    sender = _gemini_complete if complete is None else complete
    try:
        return sender(json.dumps(payload), api_key=key)
    except (
        MissingApiKeyError,
        InsightsNetworkError,
        InsightsQuotaError,
        InsightsInvalidArgumentError,
        InsightsPermissionError,
        InsightsModelNotFoundError,
        InsightsApiError,
    ):
        raise
    except Exception as exc:
        mapped = _mapped_failure(exc)
        if mapped is not None:
            raise mapped from exc
        raise


def _gemini_complete(payload_json: str, *, api_key: str) -> str:
    from google import genai
    from google.genai import types

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            timeout=TIMEOUT_SECONDS * 1000,
            retry_options=types.HttpRetryOptions(attempts=1),
        ),
    )
    response = client.models.generate_content(
        model=MODEL,
        contents=payload_json,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            temperature=0.2,
            response_mime_type="application/json",
        ),
    )
    return (response.text or "").strip()


def _mapped_failure(exc: BaseException) -> Exception | None:
    if _is_quota_failure(exc):
        return InsightsQuotaError()
    if _is_invalid_key_failure(exc):
        return MissingApiKeyError()
    if _is_network_failure(exc):
        return InsightsNetworkError()
    if _is_model_not_found(exc):
        return InsightsModelNotFoundError()
    if _is_permission_denied(exc):
        return InsightsPermissionError()
    if _is_invalid_argument(exc):
        return InsightsInvalidArgumentError()
    if _is_api_status_failure(exc):
        return InsightsApiError()
    return None


def _is_network_failure(exc: BaseException) -> bool:
    if isinstance(exc, (TimeoutError, ConnectionError)):
        return True
    if _status_code(exc) in {502, 503, 504}:
        return True
    if _status_name(exc) in {"UNAVAILABLE", "DEADLINE_EXCEEDED"}:
        return True
    name = type(exc).__name__.lower()
    text = str(exc).lower()
    return any(
        token in name or token in text
        for token in (
            "timeout",
            "timed out",
            "connection",
            "connecterror",
            "connect ",
            "unreachable",
        )
    )


def _is_quota_failure(exc: BaseException) -> bool:
    code = _status_code(exc)
    if code == 429:
        return True
    name = type(exc).__name__.lower()
    text = str(exc).lower()
    return any(
        token in text or token in name
        for token in (
            "resource_exhausted",
            "resourceexhausted",
            "insufficient_quota",
            "quota",
            "rate limit",
            "ratelimit",
            "429",
        )
    )


def _is_invalid_key_failure(exc: BaseException) -> bool:
    code = _status_code(exc)
    if code == 401:
        return True
    name = type(exc).__name__.lower()
    text = str(exc).lower()
    status = _status_name(exc)
    return any(
        token in name or token in text or token in status
        for token in (
            "api_key_invalid",
            "api key not valid",
            "invalid api key",
            "unauthenticated",
        )
    )


def _is_model_not_found(exc: BaseException) -> bool:
    if _status_code(exc) == 404 or _status_name(exc) == "NOT_FOUND":
        return True
    text = str(exc).lower()
    return "no longer available" in text or "model not found" in text


def _is_permission_denied(exc: BaseException) -> bool:
    if _status_code(exc) == 403 or _status_name(exc) == "PERMISSION_DENIED":
        return True
    name = type(exc).__name__.lower()
    text = str(exc).lower()
    return "permissiondenied" in name or "permission denied" in text


def _is_invalid_argument(exc: BaseException) -> bool:
    if _status_code(exc) == 400 or _status_name(exc) == "INVALID_ARGUMENT":
        return True
    text = str(exc).lower()
    return "invalid_argument" in text or "invalid argument" in text


def _is_api_status_failure(exc: BaseException) -> bool:
    if _status_code(exc) is not None:
        return True
    name = type(exc).__name__.lower()
    return (
        name.endswith("error")
        and any(token in name for token in ("api", "client", "server", "status"))
    )


def _status_code(exc: BaseException) -> int | None:
    for attr in ("status_code", "code"):
        value = getattr(exc, attr, None)
        if isinstance(value, int):
            return value
        if isinstance(value, str) and value.isdigit():
            return int(value)
    return None


def _status_name(exc: BaseException) -> str:
    value = getattr(exc, "status", None)
    if value is None:
        return ""
    name = getattr(value, "name", None)
    if isinstance(name, str):
        return name.upper()
    return str(value).upper()
