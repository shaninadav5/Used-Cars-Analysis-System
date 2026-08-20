"""Compact JSON aggregates for Generate Insights. No raw listing rows."""

from __future__ import annotations

from typing import Any

import duckdb
import pandas as pd

from src.analysis.dealer_owner import compute_dealer_owner
from src.analysis.price_per_mile import compute_price_per_mile
from src.analysis.state_premium import compute_state_premium
from src.analysis.title_mismatch import compute_title_mismatch
from src.analysis.tipping_age import compute_tipping_points
from src.common.paths import LISTINGS_TABLE

MAX_GROUPS = 15

PAYLOAD_KEYS = (
    "dataset",
    "kpis",
    "collector_troughs",
    "price_per_mile_by_drivetrain",
    "f150_state_premium",
    "dealer_owner_gap",
    "title_condition_mismatch",
)

_DATASET_SQL = f"""
SELECT
    count(*) AS row_count,
    min(price) AS price_min,
    median(price) AS price_median,
    quantile_cont(price, 0.95) AS price_p95,
    min(year) AS year_min,
    max(year) AS year_max
FROM "{LISTINGS_TABLE}"
"""


def _json_value(value: Any) -> Any:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, (int, float, str, bool)):
        return value
    return str(value)


def capped_records(
    frame: pd.DataFrame,
    columns: tuple[str, ...],
    limit: int = MAX_GROUPS,
) -> list[dict[str, Any]]:
    """Serialize selected columns, at most ``limit`` rows."""
    if frame is None or frame.empty:
        return []
    present = [name for name in columns if name in frame.columns]
    if not present:
        return []
    rows = []
    for row in frame[present].head(limit).itertuples(index=False):
        rows.append(
            {name: _json_value(getattr(row, name)) for name in present}
        )
    return rows


def build_payload(connection: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    """Aggregates from the five frozen analyses plus a dataset summary."""
    dataset_row = connection.execute(_DATASET_SQL).fetchone()
    dataset = {
        "row_count": _json_value(dataset_row[0]) or 0,
        "price_min": _json_value(dataset_row[1]),
        "price_median": _json_value(dataset_row[2]),
        "price_p95": _json_value(dataset_row[3]),
        "year_min": _json_value(dataset_row[4]),
        "year_max": _json_value(dataset_row[5]),
    }

    troughs = compute_tipping_points(connection)
    miles = compute_price_per_mile(connection)
    states = compute_state_premium(connection)
    dealers = compute_dealer_owner(connection)
    mismatch = compute_title_mismatch(connection)

    return {
        "dataset": dataset,
        "kpis": {
            "collector_trough": {
                "label": troughs.kpi_label,
                "value": troughs.kpi_value,
            },
            "price_per_mile": {
                "label": miles.kpi_label,
                "value": miles.kpi_value,
            },
            "f150_state_premium": {
                "label": states.kpi_label,
                "value": states.kpi_value,
            },
            "dealer_owner": {
                "label": dealers.kpi_label,
                "value": dealers.kpi_value,
            },
            "title_mismatch": {
                "label": mismatch.kpi_label,
                "value": mismatch.kpi_value,
            },
        },
        "collector_troughs": capped_records(
            troughs.troughs,
            ("manufacturer", "trough_year", "trough_age", "trough_median", "trough_n"),
        ),
        "price_per_mile_by_drivetrain": capped_records(
            miles.high_mileage,
            ("drivetrain", "median_dpm", "n"),
        ),
        "f150_state_premium": capped_records(
            states.states,
            ("state", "median_premium", "n"),
        ),
        "dealer_owner_gap": capped_records(
            dealers.taxes,
            (
                "condition_label",
                "dealer_median",
                "owner_median",
                "dealer_tax",
                "dealer_n",
                "owner_n",
            ),
        ),
        "title_condition_mismatch": capped_records(
            mismatch.by_manufacturer,
            ("manufacturer", "premium_n", "mismatch_n", "mismatch_rate"),
        ),
    }
