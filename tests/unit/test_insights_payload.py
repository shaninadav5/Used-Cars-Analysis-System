"""Payload builder: tiny in-memory DuckDB, no OpenAI, no full dataset."""

import json

import duckdb
import pandas as pd
import pytest

from src.common.paths import LISTINGS_TABLE
from src.insights.payload import (
    MAX_GROUPS,
    PAYLOAD_KEYS,
    build_payload,
    capped_records,
)


@pytest.fixture
def connection():
    with duckdb.connect(":memory:") as con:
        yield con


def load_listings(connection, rows):
    frame = pd.DataFrame(rows)
    connection.register("raw", frame)
    connection.execute(f'CREATE OR REPLACE TABLE "{LISTINGS_TABLE}" AS SELECT * FROM raw')
    connection.unregister("raw")


def sample_rows():
    return [
        {
            "id": 1,
            "price": 12000.0,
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
        },
        {
            "id": 2,
            "price": 8000.0,
            "year": 2012,
            "manufacturer": "toyota",
            "odometer": 180000.0,
            "drive": "fwd",
            "state": "tx",
            "model": "camry",
            "url": "https://example.com/cto/2",
            "condition": "good",
            "title_status": "salvage",
            "posting_date": "2021-05-01",
        },
    ]


def test_payload_has_the_contract_keys_and_is_json(connection):
    load_listings(connection, sample_rows())

    payload = build_payload(connection)

    assert tuple(payload) == PAYLOAD_KEYS
    dumped = json.dumps(payload)
    assert "raw listing" not in dumped.lower()
    assert payload["dataset"]["row_count"] == 2
    assert payload["dataset"]["price_min"] == 8000.0
    for key in (
        "collector_troughs",
        "price_per_mile_by_drivetrain",
        "f150_state_premium",
        "dealer_owner_gap",
        "title_condition_mismatch",
    ):
        assert isinstance(payload[key], list)
        assert len(payload[key]) <= MAX_GROUPS
    assert set(payload["kpis"]) == {
        "collector_trough",
        "price_per_mile",
        "f150_state_premium",
        "dealer_owner",
        "title_mismatch",
    }


def test_payload_does_not_include_row_level_mileage_series(connection):
    load_listings(connection, sample_rows())

    payload = build_payload(connection)

    assert "dollars_per_mile" not in json.dumps(payload)
    for row in payload["price_per_mile_by_drivetrain"]:
        assert "drivetrain" in row
        assert "median_dpm" in row


def test_capped_records_keeps_at_most_the_limit():
    frame = pd.DataFrame({"manufacturer": [f"m{i}" for i in range(40)], "n": range(40)})

    rows = capped_records(frame, ("manufacturer", "n"), limit=15)

    assert len(rows) == 15
    assert rows[0]["manufacturer"] == "m0"
    assert rows[-1]["manufacturer"] == "m14"
