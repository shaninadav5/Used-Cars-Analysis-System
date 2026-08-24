"""Error mapping: missing key, network, invalid response. Gemini is mocked."""

import duckdb
import pandas as pd
import pytest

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
from src.common.paths import LISTINGS_TABLE
from src.insights.client import InsightsNetworkError, MAX_RETRIES, MODEL, TIMEOUT_SECONDS
from src.insights.generate import generate_insights

VALID_BODY = """
{
  "insights": [
    {"type": "trend", "title": "T", "explanation": "Trend explanation."},
    {"type": "anomaly", "title": "A", "explanation": "Anomaly explanation."},
    {"type": "correlation", "title": "C", "explanation": "Correlation explanation."}
  ]
}
"""


@pytest.fixture
def connection():
    with duckdb.connect(":memory:") as con:
        frame = pd.DataFrame(
            [
                {
                    "id": 1,
                    "price": 10000.0,
                    "year": 2014,
                    "manufacturer": "ford",
                    "odometer": 160000.0,
                    "drive": "4wd",
                    "state": "ca",
                    "model": "f-150",
                    "url": "https://example.com/ctd/1",
                    "condition": "excellent",
                    "title_status": "clean",
                    "posting_date": "2021-05-01",
                }
            ]
        )
        con.register("raw", frame)
        con.execute(f'CREATE OR REPLACE TABLE "{LISTINGS_TABLE}" AS SELECT * FROM raw')
        con.unregister("raw")
        yield con


def test_missing_key_returns_the_shared_message_without_calling_complete(connection):
    def boom(*args, **kwargs):
        raise AssertionError("Gemini must not be called when the key is missing")

    result = generate_insights(connection, api_key="  ", complete=boom)

    assert not result.ok
    assert result.error == MISSING_API_KEY
    assert result.insights == ()


def test_unset_gemini_env_returns_the_missing_key_message(connection, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)

    def boom(*args, **kwargs):
        raise AssertionError("Gemini must not be called when the key is missing")

    result = generate_insights(connection, complete=boom)

    assert result.error == MISSING_API_KEY
    assert result.insights == ()


def test_network_failure_returns_the_shared_message(connection):
    def boom(*args, **kwargs):
        raise InsightsNetworkError("timeout")

    result = generate_insights(connection, api_key="sk-test", complete=boom)

    assert result.error == NETWORK_ERROR
    assert result.insights == ()


def test_gemini_timeout_maps_to_the_network_message(connection):
    class TimeoutException(Exception):
        pass

    result = generate_insights(
        connection,
        api_key="test-key",
        complete=_raise(TimeoutException("The request timed out after 30s")),
    )

    assert result.error == NETWORK_ERROR


def test_gemini_connect_error_maps_to_the_network_message(connection):
    class ConnectError(Exception):
        pass

    result = generate_insights(
        connection,
        api_key="test-key",
        complete=_raise(ConnectError("Failed to connect to generativelanguage.googleapis.com")),
    )

    assert result.error == NETWORK_ERROR


def test_gemini_unavailable_maps_to_the_network_message(connection):
    result = generate_insights(
        connection,
        api_key="test-key",
        complete=_raise(
            _ClientError("503 UNAVAILABLE. The service is unavailable.", code=503, status="UNAVAILABLE")
        ),
    )

    assert result.error == NETWORK_ERROR
    result = generate_insights(
        connection, api_key="sk-test", complete=lambda *args, **kwargs: "{"
    )

    assert result.error == INVALID_RESPONSE
    assert result.insights == ()


def test_empty_gemini_body_returns_the_invalid_response_message(connection):
    result = generate_insights(
        connection, api_key="test-key", complete=lambda *args, **kwargs: "  "
    )

    assert result.error == INVALID_RESPONSE
    assert result.insights == ()


def test_quota_exceeded_returns_the_shared_message(connection):
    class RateLimitError(Exception):
        pass

    def boom(*args, **kwargs):
        raise RateLimitError(
            "Error code: 429 - insufficient_quota, please check your plan and billing"
        )

    result = generate_insights(connection, api_key="sk-test", complete=boom)

    assert result.error == QUOTA_EXCEEDED
    assert result.insights == ()


def test_valid_mocked_response_returns_three_insights(connection):
    result = generate_insights(
        connection,
        api_key="sk-test",
        complete=lambda *args, **kwargs: VALID_BODY,
    )

    assert result.ok
    assert result.error is None
    assert {item.type for item in result.insights} == {
        "trend",
        "anomaly",
        "correlation",
    }


def test_client_uses_gemini_flash_and_a_30_second_timeout():
    assert MODEL == "gemini-3.6-flash"
    assert TIMEOUT_SECONDS == 30
    assert MAX_RETRIES == 0


class _ClientError(Exception):
    def __init__(self, message: str, *, code: int, status: str):
        super().__init__(message)
        self.code = code
        self.status = status


def _raise(error: Exception):
    def boom(*args, **kwargs):
        raise error

    return boom


def test_invalid_argument_returns_the_shared_message(connection):
    result = generate_insights(
        connection,
        api_key="test-key",
        complete=_raise(
            _ClientError(
                "400 INVALID_ARGUMENT. Request contains an invalid argument.",
                code=400,
                status="INVALID_ARGUMENT",
            )
        ),
    )

    assert result.error == INVALID_ARGUMENT
    assert result.insights == ()


def test_permission_denied_returns_the_shared_message(connection):
    result = generate_insights(
        connection,
        api_key="test-key",
        complete=_raise(
            _ClientError(
                "403 PERMISSION_DENIED. Requests from this API key are blocked.",
                code=403,
                status="PERMISSION_DENIED",
            )
        ),
    )

    assert result.error == PERMISSION_DENIED
    assert result.insights == ()


def test_model_not_found_returns_the_shared_message(connection):
    result = generate_insights(
        connection,
        api_key="test-key",
        complete=_raise(
            _ClientError(
                "404 NOT_FOUND. This model models/gemini-2.0-flash is no longer available.",
                code=404,
                status="NOT_FOUND",
            )
        ),
    )

    assert result.error == MODEL_NOT_FOUND
    assert result.insights == ()


def test_invalid_api_key_still_maps_to_the_missing_key_message(connection):
    result = generate_insights(
        connection,
        api_key="test-key",
        complete=_raise(
            _ClientError(
                "400 INVALID_ARGUMENT. API key not valid. Please pass a valid API key.",
                code=400,
                status="INVALID_ARGUMENT",
            )
        ),
    )

    assert result.error == MISSING_API_KEY


def test_other_http_errors_still_map_to_the_generic_api_message(connection):
    result = generate_insights(
        connection,
        api_key="test-key",
        complete=_raise(
            _ClientError("500 INTERNAL. Backend error.", code=500, status="INTERNAL")
        ),
    )

    assert result.error == API_ERROR


def test_simulate_env_network_does_not_call_gemini(connection, monkeypatch):
    monkeypatch.setenv("UC_SIMULATE_INSIGHTS_ERROR", "network")

    def boom(*args, **kwargs):
        raise AssertionError("Gemini must not be called when simulating a network error")

    result = generate_insights(connection, api_key="test-key", complete=boom)

    assert result.error == NETWORK_ERROR
    assert result.insights == ()


def test_simulate_env_missing_and_invalid(connection, monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("Gemini must not be called when simulating an error")

    monkeypatch.setenv("UC_SIMULATE_INSIGHTS_ERROR", "missing")
    assert generate_insights(connection, api_key="test-key", complete=boom).error == MISSING_API_KEY

    monkeypatch.setenv("UC_SIMULATE_INSIGHTS_ERROR", "invalid")
    assert generate_insights(connection, api_key="test-key", complete=boom).error == INVALID_RESPONSE
