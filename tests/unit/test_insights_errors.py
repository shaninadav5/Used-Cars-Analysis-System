"""Error mapping: missing key, network, invalid response. OpenAI is mocked."""

import duckdb
import pandas as pd
import pytest

from src.common.messages import INVALID_RESPONSE, MISSING_API_KEY, NETWORK_ERROR, QUOTA_EXCEEDED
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
        raise AssertionError("OpenAI must not be called when the key is missing")

    result = generate_insights(connection, api_key="  ", complete=boom)

    assert not result.ok
    assert result.error == MISSING_API_KEY
    assert result.insights == ()


def test_network_failure_returns_the_shared_message(connection):
    def boom(*args, **kwargs):
        raise InsightsNetworkError("timeout")

    result = generate_insights(connection, api_key="sk-test", complete=boom)

    assert result.error == NETWORK_ERROR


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


def test_invalid_model_json_returns_the_shared_message(connection):
    result = generate_insights(
        connection, api_key="sk-test", complete=lambda *args, **kwargs: "{"
    )

    assert result.error == INVALID_RESPONSE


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


def test_client_uses_gpt4o_mini_and_a_30_second_timeout():
    assert MODEL == "gpt-4o-mini"
    assert TIMEOUT_SECONDS == 30
    assert MAX_RETRIES == 0
