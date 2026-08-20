"""Analysis 3: State Model Premium for the Ford F-150.

The question is how F-150 prices vary by state after holding age and mileage
roughly fixed. A raw state average is mostly which trucks each state lists.
This query compares each listing to the national median in the same year
bucket and mileage bucket, then takes the median of those gaps per state.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from src.analysis.style import DPI, FIGSIZE_TALL
from src.common.paths import LISTINGS_TABLE, charts_dir

MAX_ODOMETER = 500_000
MIN_STATE_N = 30
CHART_STATES = 10
CHART_FILENAME = "state_model_premium.png"
ANALYSIS_TITLE = "State Model Premium"

SQL_INTRO = (
    "This query isolates Ford F-150 listings, groups them by year and mileage "
    "bands, and calculates the percentage deviation of each listing from the "
    "national median to determine the local state premium."
)


def premium_sql(
    table: str = LISTINGS_TABLE,
    max_odometer: int = MAX_ODOMETER,
    min_n: int = MIN_STATE_N,
) -> str:
    """Median F-150 premium vs the national cell median, by state."""
    return f"""
WITH f150 AS (
    SELECT
        upper(trim(state)) AS state,
        price,
        CASE
            WHEN year < 2005 THEN 'pre-2005'
            WHEN year < 2010 THEN '2005–2009'
            WHEN year < 2015 THEN '2010–2014'
            WHEN year < 2019 THEN '2015–2018'
            ELSE '2019+'
        END AS year_bucket,
        CASE
            WHEN odometer < 50000 THEN '0–50k'
            WHEN odometer < 100000 THEN '50–100k'
            WHEN odometer < 150000 THEN '100–150k'
            ELSE '150k+'
        END AS mileage_bucket
    FROM "{table}"
    WHERE regexp_replace(lower(trim(coalesce(model, ''))), '[^a-z0-9]', '', 'g')
          LIKE 'f150%'
      AND state IS NOT NULL
      AND trim(state) <> ''
      AND year IS NOT NULL
      AND odometer IS NOT NULL
      AND odometer > 0
      AND odometer <= {int(max_odometer)}
      AND price > 0
),
celled AS (
    SELECT
        state,
        price,
        median(price) OVER (PARTITION BY year_bucket, mileage_bucket)
            AS national_cell_median
    FROM f150
),
premia AS (
    SELECT
        state,
        price / national_cell_median - 1 AS premium
    FROM celled
    WHERE national_cell_median > 0
)
SELECT
    state,
    median(premium) AS median_premium,
    count(*) AS n
FROM premia
GROUP BY state
HAVING count(*) >= {int(min_n)}
ORDER BY median_premium DESC, state
"""


@dataclass(frozen=True)
class StatePremiumResult:
    states: pd.DataFrame
    sql: str
    kpi_label: str
    kpi_value: str
    explanation: str


def _pct(value: float) -> str:
    return f"{value * 100:+.1f}%"


def _kpi(states: pd.DataFrame) -> tuple[str, str]:
    label = "Largest F-150 state premium vs national median after year and mileage"
    if states.empty:
        return label, "no states met the sample floor"
    high = states.iloc[0]
    low = states.iloc[-1]
    return (
        label,
        (
            f"{high.state} {_pct(float(high.median_premium))} "
            f"(n={int(high.n):,}); "
            f"{low.state} {_pct(float(low.median_premium))} "
            f"(n={int(low.n):,})"
        ),
    )


def _explain(states: pd.DataFrame) -> str:
    if states.empty:
        return (
            "No state had enough Ford F-150 listings after matching the model "
            "name and dropping missing year, state, or unusable odometer, so a "
            "controlled premium could not be computed. A raw state price map "
            "would have mixed different trucks; this query never got that far."
        )
    _, value = _kpi(states)
    return (
        "A raw map of average pickup prices by state mostly shows what people "
        "list, not what an F-150 costs. This query keeps Ford F-150s only "
        "(f-150, f150, f 150), compares each listing to the national median in "
        "the same year band and mileage band, then takes the median of those "
        f"gaps per state. {value}. That gap is a local premium or discount for "
        "the same kind of truck, not a mix of new luxury listings in one state "
        "and old work trucks in another."
    )


def compute_state_premium(
    connection: duckdb.DuckDBPyConnection,
    table: str = LISTINGS_TABLE,
    max_odometer: int = MAX_ODOMETER,
    min_n: int = MIN_STATE_N,
) -> StatePremiumResult:
    sql = premium_sql(table=table, max_odometer=max_odometer, min_n=min_n)
    states = connection.execute(sql).fetchdf()
    label, value = _kpi(states)
    return StatePremiumResult(
        states=states,
        sql=sql.strip(),
        kpi_label=label,
        kpi_value=value,
        explanation=_explain(states),
    )


def _bars(states: pd.DataFrame, k: int = CHART_STATES) -> pd.DataFrame:
    if states.empty:
        return states
    ordered = states.sort_values("median_premium")
    return pd.concat([ordered.head(k), ordered.tail(k)]).drop_duplicates(
        subset=["state"]
    )


def write_state_premium_chart(
    result: StatePremiumResult,
    path: Path | None = None,
) -> Path:
    """Horizontal bars: steepest F-150 discounts and premiums by state."""
    target = Path(path) if path is not None else charts_dir() / CHART_FILENAME
    target.parent.mkdir(parents=True, exist_ok=True)

    frame = _bars(result.states).sort_values("median_premium")
    plt.figure(figsize=FIGSIZE_TALL)
    if frame.empty:
        plt.text(0.5, 0.5, "No state premiums to plot", ha="center")
        plt.axis("off")
    else:
        frame = frame.copy()
        plt.barh(
            frame["state"],
            frame["median_premium"],
            color=["#b35c5c" if v < 0 else "#4a7c59" for v in frame["median_premium"]],
        )
        plt.axvline(0, color="black", linewidth=0.8)
        plt.xlabel("Median gap vs national F-150 in the same year and mileage band")
        plt.ylabel("State")
        plt.title(ANALYSIS_TITLE)
        plt.tight_layout()

    plt.savefig(target, dpi=DPI, bbox_inches="tight")
    plt.close()
    return target
