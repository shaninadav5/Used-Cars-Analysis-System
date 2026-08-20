"""Analysis 1: From Depreciation to Appreciation — minimum-price trough.

The question is: for which manufacturers do older cars start getting more
expensive, and in which manufacturing year does that begin? The trough is the
cheapest year on the brand's median-price curve, kept only when both an older
year and a newer year cost more — the turn from depreciation to appreciation.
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

from src.analysis.style import DPI, FIGSIZE
from src.common.paths import LISTINGS_TABLE, charts_dir

MIN_LISTINGS_PER_YEAR = 25
MIN_YEARS = 10
MIN_TROUGH_AGE = 15
CHART_FILENAME = "collector_tipping_age.png"
ANALYSIS_TITLE = (
    "From Depreciation to Appreciation: "
    "Minimum-Price Trough Analysis for Older Vehicles"
)
MAX_CHART_BRANDS = 8

SQL_INTRO = (
    "Calculating the median prices for every manufacturer and manufacturing year "
    "combination in DuckDB to identify the trough year where the trend shifts from "
    "depreciation to appreciation."
)

EXPLANATION = (
    "This analysis identifies a fascinating economic and behavioral phenomenon "
    'in the used-car market — the transition from a "depreciating old car" to a '
    "rebounding collector's asset."
)


def chart_manufacturers(
    troughs: pd.DataFrame, max_brands: int = MAX_CHART_BRANDS
) -> list[str]:
    """Brands drawn on the chart: earliest troughs plus the latest (the KPI ends)."""
    if troughs.empty:
        return []
    ordered = troughs.sort_values(["trough_year", "manufacturer"], kind="mergesort")
    latest = str(ordered.iloc[-1]["manufacturer"])
    room = max(max_brands - 1, 0)
    chosen: list[str] = []
    for name in ordered["manufacturer"].head(room):
        label = str(name)
        if label not in chosen:
            chosen.append(label)
    if latest not in chosen:
        chosen.append(latest)
    return chosen[:max_brands]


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
    label = "Brands whose older cars start getting more expensive"
    if troughs.empty:
        return label, "0"
    earliest = troughs.sort_values(["trough_year", "manufacturer"]).iloc[0]
    latest = troughs.sort_values(["trough_year", "manufacturer"]).iloc[-1]
    value = (
        f"{len(troughs)} brands; earliest turning year {int(earliest.trough_year)} "
        f"({earliest.manufacturer}), latest {int(latest.trough_year)} "
        f"({latest.manufacturer})"
    )
    return label, value


def _explain(troughs: pd.DataFrame) -> str:
    if troughs.empty:
        return (
            "No manufacturer met the sample floor and showed a year after which "
            "older cars start getting more expensive: a cheapest year with both "
            "an older year and a newer year priced higher. Public notebooks plot "
            "the raw price-versus-year cloud; this query reports that turning year."
        )
    earliest = troughs.sort_values(["trough_year", "manufacturer"]).iloc[0]
    latest = troughs.sort_values(["trough_year", "manufacturer"]).iloc[-1]
    names = ", ".join(chart_manufacturers(troughs))
    facts = (
        f"{len(troughs)} manufacturers have a year after which older cars start "
        f"getting more expensive, under the sample floor of {MIN_LISTINGS_PER_YEAR} "
        f"listings per year and {MIN_YEARS} years of data. That turning year is "
        f"the cheapest manufacturing year on the median-price curve, kept only "
        f"when an older year and a newer year are both more expensive. The "
        f"earliest turning year is {int(earliest.trough_year)} "
        f"({earliest.manufacturer}, age {int(earliest.trough_age)}); the latest is "
        f"{int(latest.trough_year)} ({latest.manufacturer}). Brands in this set "
        f"include {names}. The question is when older cars start getting more "
        f"expensive, not a global scatter of every listing's price against year."
    )
    return f"{facts}\n\n{EXPLANATION}"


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
        brands = chart_manufacturers(troughs)
        series = series[series["manufacturer"].isin(brands)]

    plt.figure(figsize=FIGSIZE)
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
        plt.title(
            "From Depreciation to Appreciation:\n"
            "Minimum-Price Trough Analysis for Older Vehicles"
        )
        plt.legend(title="Manufacturer", bbox_to_anchor=(1.02, 1), loc="upper left")
        plt.tight_layout()

    plt.savefig(target, dpi=DPI, bbox_inches="tight")
    plt.close()
    return target
