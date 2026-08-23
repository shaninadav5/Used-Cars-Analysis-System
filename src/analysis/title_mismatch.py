"""Analysis 5: Title-Condition Mismatch.

A salvage, rebuilt, or parts-only title advertised as excellent, new, or
like-new is the anomaly. Public notebooks rarely cross those two fields. The
KPI is the share of premium-condition listings that carry a problem title,
not a scatter of salvage asking prices.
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

MIN_PREMIUM_N = 50
CHART_FILENAME = "title_condition_mismatch.png"
ANALYSIS_TITLE = "Title-Condition Mismatch Analysis"

SQL_INTRO = (
    "The comparison is between the vehicle's **official legal title status** "
    "(such as clean, rebuilt, salvage, or parts only) and the **verbal condition "
    "description** chosen by the seller in the listing (such as excellent, new, "
    "like new, or good)."
)

PREMIUM_CONDITIONS = ("excellent", "new", "like new")
PROBLEM_TITLES = ("salvage", "rebuilt", "parts only")


def _labeled_sql(table: str) -> str:
    return f"""
SELECT
    manufacturer,
    price,
    CASE
        WHEN title_status IS NULL OR trim(CAST(title_status AS VARCHAR)) = ''
            THEN 'missing'
        ELSE lower(trim(CAST(title_status AS VARCHAR)))
    END AS title_label,
    CASE
        WHEN condition IS NULL OR trim(CAST(condition AS VARCHAR)) = ''
            THEN 'missing'
        ELSE lower(trim(CAST(condition AS VARCHAR)))
    END AS condition_label
FROM "{table}"
"""


def kpi_sql(table: str = LISTINGS_TABLE) -> str:
    """Overall mismatch rate among premium-condition listings."""
    premium = ", ".join(f"'{c}'" for c in PREMIUM_CONDITIONS)
    problem = ", ".join(f"'{t}'" for t in PROBLEM_TITLES)
    return f"""
WITH labeled AS (
{_labeled_sql(table)}
)
SELECT
    count(*) FILTER (WHERE condition_label IN ({premium})) AS premium_n,
    count(*) FILTER (
        WHERE condition_label IN ({premium})
          AND title_label IN ({problem})
    ) AS mismatch_n
FROM labeled
"""


def crosstab_sql(table: str = LISTINGS_TABLE) -> str:
    """Counts of title_status × condition for the heatmap."""
    return f"""
WITH labeled AS (
{_labeled_sql(table)}
)
SELECT
    title_label,
    condition_label,
    count(*) AS n,
    median(price) AS median_price
FROM labeled
GROUP BY title_label, condition_label
ORDER BY title_label, condition_label
"""


def by_manufacturer_sql(
    table: str = LISTINGS_TABLE,
    min_n: int = MIN_PREMIUM_N,
) -> str:
    """Mismatch rate among premium listings, by manufacturer."""
    premium = ", ".join(f"'{c}'" for c in PREMIUM_CONDITIONS)
    problem = ", ".join(f"'{t}'" for t in PROBLEM_TITLES)
    return f"""
WITH labeled AS (
{_labeled_sql(table)}
),
counted AS (
    SELECT
        manufacturer,
        count(*) FILTER (WHERE condition_label IN ({premium})) AS premium_n,
        count(*) FILTER (
            WHERE condition_label IN ({premium})
              AND title_label IN ({problem})
        ) AS mismatch_n
    FROM labeled
    WHERE manufacturer IS NOT NULL
      AND trim(manufacturer) <> ''
    GROUP BY manufacturer
)
SELECT
    manufacturer,
    premium_n,
    mismatch_n,
    mismatch_n * 1.0 / premium_n AS mismatch_rate
FROM counted
WHERE premium_n >= {int(min_n)}
ORDER BY mismatch_rate DESC, manufacturer
"""


@dataclass(frozen=True)
class MismatchResult:
    kpi_row: pd.DataFrame
    crosstab: pd.DataFrame
    by_manufacturer: pd.DataFrame
    sql: str
    kpi_label: str
    kpi_value: str
    explanation: str


def _kpi(kpi_row: pd.DataFrame) -> tuple[str, str]:
    label = (
        "Share of excellent/new/like-new listings with salvage, rebuilt, "
        "or parts-only title"
    )
    if kpi_row.empty:
        return label, "no rows"
    premium_n = int(kpi_row["premium_n"].iloc[0])
    mismatch_n = int(kpi_row["mismatch_n"].iloc[0])
    if premium_n == 0:
        return label, "no premium-condition listings"
    rate = mismatch_n / premium_n
    return (
        label,
        f"{rate * 100:.2f}% ({mismatch_n:,} of {premium_n:,} premium listings)",
    )


def _explain(kpi_row: pd.DataFrame, by_manufacturer: pd.DataFrame) -> str:
    _, value = _kpi(kpi_row)
    if "no premium" in value or value == "no rows":
        return (
            "There were no excellent, new, or like-new listings, so a "
            "title-condition mismatch rate could not be computed."
        )
    premium_n = int(kpi_row["premium_n"].iloc[0])
    mismatch_n = int(kpi_row["mismatch_n"].iloc[0])
    rate = mismatch_n / premium_n * 100
    top_clause = ""
    if (
        not by_manufacturer.empty
        and float(by_manufacturer["mismatch_rate"].iloc[0]) > 0
    ):
        row = by_manufacturer.iloc[0]
        top_clause = (
            f", with {str(row.manufacturer).title()} recording the highest "
            f"manufacturer rate at {float(row.mismatch_rate) * 100:.2f}% among "
            "brands with sufficient volume"
        )
    return (
        "This is not a price histogram or a salvage scatter, but rather a "
        "cross-tabulation of legal title status (salvage, rebuilt, or "
        "parts only) against the seller-declared physical condition "
        "(excellent, new, or like new). The "
        f"analysis reveals that {rate:.2f}% of premium listings "
        f"({mismatch_n:,} out of {premium_n:,}) exhibit this mismatch"
        f"{top_clause}. A salvage- or parts-only-titled vehicle sold under "
        "an \"excellent\" or \"new\" condition label represents a critical market "
        "anomaly—suggesting either that the condition field is used purely "
        "as marketing copy or that listings are masking branded titles. This "
        "mismatch rate serves as a key performance indicator (KPI) for "
        "evaluating transparency and reporting reliability in used-car "
        "classifieds."
    )


def compute_title_mismatch(
    connection: duckdb.DuckDBPyConnection,
    table: str = LISTINGS_TABLE,
    min_n: int = MIN_PREMIUM_N,
) -> MismatchResult:
    sql = kpi_sql(table=table)
    kpi_row = connection.execute(sql).fetchdf()
    crosstab = connection.execute(crosstab_sql(table=table)).fetchdf()
    by_manufacturer = connection.execute(
        by_manufacturer_sql(table=table, min_n=min_n)
    ).fetchdf()
    label, value = _kpi(kpi_row)
    return MismatchResult(
        kpi_row=kpi_row,
        crosstab=crosstab,
        by_manufacturer=by_manufacturer,
        sql=sql.strip(),
        kpi_label=label,
        kpi_value=value,
        explanation=_explain(kpi_row, by_manufacturer),
    )


def write_title_mismatch_chart(
    result: MismatchResult,
    path: Path | None = None,
) -> Path:
    """Heatmap of listing counts by title status and declared condition."""
    target = Path(path) if path is not None else charts_dir() / CHART_FILENAME
    target.parent.mkdir(parents=True, exist_ok=True)

    plt.figure(figsize=FIGSIZE)
    if result.crosstab.empty:
        plt.text(0.5, 0.5, "No title/condition counts to plot", ha="center")
        plt.axis("off")
    else:
        pivot = result.crosstab.pivot_table(
            index="title_label",
            columns="condition_label",
            values="n",
            fill_value=0,
        )
        sns.heatmap(pivot, annot=True, fmt=".0f", cmap="YlOrRd", annot_kws={"size": 7})
        plt.xlabel("Declared condition")
        plt.ylabel("Title status")
        plt.title(ANALYSIS_TITLE)
        plt.tight_layout()

    plt.savefig(target, dpi=DPI, bbox_inches="tight")
    plt.close()
    return target
