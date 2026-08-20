"""Analysis 1: collector tipping age by manufacturer.

Public notebooks plot raw price vs year. This module asks a narrower question:
at which manufacturing year does a brand's median listing price stop falling
and start rising as cars get older, and only if that trough is interior — at
least one older year is more expensive. A brand that only gets cheaper as it
ages is not a collector U-turn.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

from src.common.paths import LISTINGS_TABLE, charts_dir

MIN_LISTINGS_PER_YEAR = 25
MIN_YEARS = 10
MIN_TROUGH_AGE = 15
CHART_FILENAME = "collector_tipping_age.png"
MAX_CHART_BRANDS = 8


def trough_sql(
    table: str = LISTINGS_TABLE,
    min_n: int = MIN_LISTINGS_PER_YEAR,
    min_years: int = MIN_YEARS,
    min_age: int = MIN_TROUGH_AGE,
) -> str:
    """SQL that returns one trough row per collector manufacturer.

    A trough counts only when it is interior on both sides (an older year and a
    newer year are more expensive) and the turning cars are actually old. A
    cheap 2021 listing cluster is not a collector market.
    """
    return f"""
WITH yearly AS (
    SELECT
        manufacturer,
        CAST(year AS INTEGER) AS year,
        median(price) AS median_price,
        count(*) AS n
    FROM "{table}"
    WHERE year IS NOT NULL
      AND manufacturer IS NOT NULL
      AND trim(manufacturer) <> ''
    GROUP BY 1, 2
    HAVING count(*) >= {int(min_n)}
),
eligible AS (
    SELECT yearly.*
    FROM yearly
    WHERE manufacturer IN (
        SELECT manufacturer FROM yearly GROUP BY 1 HAVING count(*) >= {int(min_years)}
    )
),
ranked AS (
    SELECT
        manufacturer,
        year,
        median_price,
        n,
        row_number() OVER (
            PARTITION BY manufacturer ORDER BY median_price ASC, year ASC
        ) AS rk
    FROM eligible
),
trough AS (
    SELECT manufacturer, year AS trough_year, median_price AS trough_median, n AS trough_n
    FROM ranked
    WHERE rk = 1
),
reference AS (
    SELECT CAST(
        coalesce(
            max(date_part('year', try_cast(posting_date AS TIMESTAMP))),
            2021
        ) AS INTEGER
    ) AS listing_year
    FROM "{table}"
),
collector AS (
    SELECT trough.*, reference.listing_year - trough.trough_year AS trough_age
    FROM trough, reference
    WHERE (reference.listing_year - trough.trough_year) >= {int(min_age)}
      AND EXISTS (
        SELECT 1 FROM eligible older
        WHERE older.manufacturer = trough.manufacturer
          AND older.year < trough.trough_year
          AND older.median_price > trough.trough_median
      )
      AND EXISTS (
        SELECT 1 FROM eligible newer
        WHERE newer.manufacturer = trough.manufacturer
          AND newer.year > trough.trough_year
          AND newer.median_price > trough.trough_median
      )
)
SELECT
    manufacturer,
    trough_year,
    trough_median,
    trough_n,
    trough_age
FROM collector
ORDER BY trough_year, manufacturer
"""


def yearly_sql(
    table: str = LISTINGS_TABLE,
    min_n: int = MIN_LISTINGS_PER_YEAR,
) -> str:
    """SQL for the median-price series used by the chart."""
    return f"""
SELECT
    manufacturer,
    CAST(year AS INTEGER) AS year,
    median(price) AS median_price,
    count(*) AS n
FROM "{table}"
WHERE year IS NOT NULL
  AND manufacturer IS NOT NULL
  AND trim(manufacturer) <> ''
GROUP BY 1, 2
HAVING count(*) >= {int(min_n)}
ORDER BY manufacturer, year
"""


@dataclass(frozen=True)
class TippingResult:
    troughs: pd.DataFrame
    yearly: pd.DataFrame
    sql: str
    kpi_label: str
    kpi_value: str
    explanation: str

    @property
    def collector_count(self) -> int:
        return len(self.troughs)


def _kpi(troughs: pd.DataFrame) -> tuple[str, str]:
    label = "Collector manufacturers with an interior price trough"
    if troughs.empty:
        return label, "0"
    earliest = troughs.sort_values(["trough_year", "manufacturer"]).iloc[0]
    latest = troughs.sort_values(["trough_year", "manufacturer"]).iloc[-1]
    value = (
        f"{len(troughs)} brands; earliest trough {int(earliest.trough_year)} "
        f"({earliest.manufacturer}), latest {int(latest.trough_year)} "
        f"({latest.manufacturer})"
    )
    return label, value


def _explain(troughs: pd.DataFrame) -> str:
    if troughs.empty:
        return (
            "No manufacturer met the sample floor and showed an interior trough: "
            "a year of minimum median price with at least one older year priced "
            "higher. That is the test that separates a collector U-turn from a "
            "brand that only gets cheaper as it ages. Public notebooks plot the "
            "raw price-versus-year cloud; this query reports the turning year."
        )
    earliest = troughs.sort_values(["trough_year", "manufacturer"]).iloc[0]
    latest = troughs.sort_values(["trough_year", "manufacturer"]).iloc[-1]
    names = ", ".join(str(name) for name in troughs["manufacturer"].head(8))
    return (
        f"{len(troughs)} manufacturers show a collector U-turn under the sample "
        f"floor of {MIN_LISTINGS_PER_YEAR} listings per year and {MIN_YEARS} years "
        f"of data. The trough is the manufacturing year of lowest median price, "
        f"kept only when an older year is more expensive, so the curve actually "
        f"turns. The earliest trough is {int(earliest.trough_year)} "
        f"({earliest.manufacturer}, age {int(earliest.trough_age)}); the latest is "
        f"{int(latest.trough_year)} ({latest.manufacturer}). Brands in this set "
        f"include {names}. That turning year is the KPI, not a global scatter of "
        f"every listing's price against year."
    )


def compute_tipping_points(
    connection: duckdb.DuckDBPyConnection,
    table: str = LISTINGS_TABLE,
    min_n: int = MIN_LISTINGS_PER_YEAR,
    min_years: int = MIN_YEARS,
    min_age: int = MIN_TROUGH_AGE,
) -> TippingResult:
    """Run the collector-trough query against an already-loaded table."""
    sql = trough_sql(
        table=table, min_n=min_n, min_years=min_years, min_age=min_age
    )
    troughs = connection.execute(sql).fetchdf()
    yearly = connection.execute(yearly_sql(table=table, min_n=min_n)).fetchdf()
    label, value = _kpi(troughs)
    return TippingResult(
        troughs=troughs,
        yearly=yearly,
        sql=sql.strip(),
        kpi_label=label,
        kpi_value=value,
        explanation=_explain(troughs),
    )


def write_tipping_chart(
    result: TippingResult,
    path: Path | None = None,
) -> Path:
    """Multi-line median price vs year, with a marker on each trough."""
    target = Path(path) if path is not None else charts_dir() / CHART_FILENAME
    target.parent.mkdir(parents=True, exist_ok=True)

    troughs = result.troughs
    series = result.yearly
    if not troughs.empty:
        brands = list(troughs["manufacturer"].head(MAX_CHART_BRANDS))
        series = series[series["manufacturer"].isin(brands)]

    plt.figure(figsize=(10, 6))
    if series.empty:
        plt.text(0.5, 0.5, "No collector troughs under the sample floor", ha="center")
        plt.axis("off")
    else:
        sns.lineplot(
            data=series,
            x="year",
            y="median_price",
            hue="manufacturer",
            marker="o",
            linewidth=2,
        )
        if not troughs.empty:
            marks = troughs[troughs["manufacturer"].isin(series["manufacturer"])]
            plt.scatter(
                marks["trough_year"],
                marks["trough_median"],
                s=80,
                zorder=5,
                c="black",
                label="trough",
            )
        plt.xlabel("Manufacturing year")
        plt.ylabel("Median listing price (USD)")
        plt.title("Collector U-turn: median price vs year (marker = trough)")
        plt.legend(title="Manufacturer", bbox_to_anchor=(1.02, 1), loc="upper left")
        plt.tight_layout()

    plt.savefig(target, dpi=120, bbox_inches="tight")
    plt.close()
    return target
