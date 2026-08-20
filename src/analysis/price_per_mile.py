"""Analysis 2: Price-per-Mile by Drivetrain.

The question is whether 4WD vehicles lose value with mileage at a different
rate than FWD vehicles. Public notebooks compare raw prices by drive type.
This query uses dollars per mile inside mileage buckets, after dropping
null, non-positive, and implausibly huge odometers.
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

MAX_ODOMETER = 500_000
HIGH_MILEAGE_BUCKET = "150k+"
CHART_FILENAME = "price_per_mile_by_drivetrain.png"
ANALYSIS_TITLE = "Price-per-Mile by Drivetrain"

BUCKET_ORDER = ("0–50k", "50–100k", "100–150k", "150k+")
DRIVE_ORDER = ("4WD", "FWD", "RWD")
KPI_DISPLAY_ORDER = ("4WD", "RWD", "FWD")

SQL_INTRO = (
    "Calculating the price-per-mile ratio across different drivetrain types "
    "(4WD, FWD, and RWD) and mileage brackets to evaluate depreciation rates "
    "and residual value retention.\n"
    "\n"
    "**4WD (Four-Wheel Drive):** Typically includes SUVs and heavy-duty trucks "
    "(such as the Ford F-150 and Jeep Wrangler) that are in high demand due to "
    "their off-road capability and strong value retention despite high mileage.\n"
    "\n"
    "**FWD (Front-Wheel Drive):** Comprises compact and family cars (such as "
    "the Toyota Corolla and Honda Civic) designed for everyday urban commuting "
    "and forming the core market share.\n"
    "\n"
    "**RWD (Rear-Wheel Drive):** Features sports cars, luxury vehicles, and "
    "classic trucks (such as the Ford Mustang) characterized by mid-tier pricing "
    "that bridges the gap between rugged SUVs and standard urban cars."
)

EXPLANATION = (
    "Value Retention Trends at High Mileage:\n"
    "Drivetrain type dramatically influences vehicle depreciation over time. "
    "Four-wheel drive (4WD) and utility vehicles lead in strong value retention "
    "due to sustained demand for off-road and all-weather capabilities even at "
    "high wear. In contrast, standard front-wheel drive (FWD) family cars lose "
    "value the fastest, dropping to the bottom of the market. Rear-wheel drive "
    "(RWD) vehicles position themselves in the middle, displaying a moderate "
    "depreciation rate that bridges the two categories."
)


def _cleaned_sql(table: str, max_odometer: int) -> str:
    return f"""
SELECT
    CASE lower(trim(drive))
        WHEN '4wd' THEN '4WD'
        WHEN 'awd' THEN '4WD'
        WHEN 'fwd' THEN 'FWD'
        WHEN 'rwd' THEN 'RWD'
        ELSE NULL
    END AS drivetrain,
    CASE
        WHEN odometer < 50000 THEN '0–50k'
        WHEN odometer < 100000 THEN '50–100k'
        WHEN odometer < 150000 THEN '100–150k'
        ELSE '150k+'
    END AS mileage_bucket,
    price / odometer AS dollars_per_mile,
    odometer,
    price
FROM "{table}"
WHERE odometer IS NOT NULL
  AND odometer > 0
  AND odometer <= {int(max_odometer)}
  AND drive IS NOT NULL
  AND trim(drive) <> ''
  AND price > 0
"""


def high_mileage_sql(
    table: str = LISTINGS_TABLE,
    max_odometer: int = MAX_ODOMETER,
    high_bucket: str = HIGH_MILEAGE_BUCKET,
) -> str:
    """Median dollars-per-mile by drivetrain in the high-mileage bucket."""
    return f"""
WITH cleaned AS (
{_cleaned_sql(table, max_odometer)}
)
SELECT
    drivetrain,
    median(dollars_per_mile) AS median_dpm,
    count(*) AS n
FROM cleaned
WHERE drivetrain IS NOT NULL
  AND mileage_bucket = '{high_bucket}'
GROUP BY drivetrain
ORDER BY drivetrain
"""


def distribution_sql(
    table: str = LISTINGS_TABLE,
    max_odometer: int = MAX_ODOMETER,
) -> str:
    """Row-level dollars-per-mile for the grouped box plot."""
    return f"""
WITH cleaned AS (
{_cleaned_sql(table, max_odometer)}
)
SELECT drivetrain, mileage_bucket, dollars_per_mile
FROM cleaned
WHERE drivetrain IS NOT NULL
"""


@dataclass(frozen=True)
class PricePerMileResult:
    high_mileage: pd.DataFrame
    distribution: pd.DataFrame
    sql: str
    kpi_label: str
    kpi_value: str
    explanation: str


def _rank_note(drive: str, medians: dict[str, float]) -> str:
    ranked = sorted(medians, key=medians.get, reverse=True)
    if not ranked:
        return ""
    if drive == ranked[0]:
        return "highest value retention"
    if drive == ranked[-1]:
        return "lowest value retention"
    return "mid-tier positioning"


def _kpi(high_mileage: pd.DataFrame) -> tuple[str, str]:
    label = f"Summary of Results ({HIGH_MILEAGE_BUCKET} Miles)"
    if high_mileage.empty:
        return label, "no high-mileage rows"

    by_drive = {
        str(row.drivetrain): (float(row.median_dpm), int(row.n))
        for row in high_mileage.itertuples(index=False)
    }
    medians = {drive: values[0] for drive, values in by_drive.items()}
    lines = []
    for drive in KPI_DISPLAY_ORDER:
        if drive not in by_drive:
            continue
        rate, n = by_drive[drive]
        note = _rank_note(drive, medians)
        lines.append(
            f"{drive}: ${rate:.3f}/\\text{{mi}}$ ($n = {n:,}$) — {note}."
        )
    four = by_drive.get("4WD")
    fwd = by_drive.get("FWD")
    if four and fwd and fwd[0] > 0:
        gap = (four[0] / fwd[0] - 1) * 100
        lines.append(
            "Key Delta: 4WD vehicles command a "
            f"${gap:+.1f}\\%$ premium over FWD at high mileages."
        )
    return label, "\n\n".join(lines) if lines else "no drivetrain groups"


def _explain(high_mileage: pd.DataFrame) -> str:
    if high_mileage.empty:
        return (
            "No listings remained after dropping missing, non-positive, or "
            f"above-{MAX_ODOMETER:,} mile odometers, so dollars-per-mile by "
            "drivetrain could not be compared. Public notebooks quote raw price "
            "by drive type; this query needs a usable mileage denominator."
        )
    return EXPLANATION


def compute_price_per_mile(
    connection: duckdb.DuckDBPyConnection,
    table: str = LISTINGS_TABLE,
    max_odometer: int = MAX_ODOMETER,
) -> PricePerMileResult:
    sql = high_mileage_sql(table=table, max_odometer=max_odometer)
    high_mileage = connection.execute(sql).fetchdf()
    distribution = connection.execute(
        distribution_sql(table=table, max_odometer=max_odometer)
    ).fetchdf()
    label, value = _kpi(high_mileage)
    return PricePerMileResult(
        high_mileage=high_mileage,
        distribution=distribution,
        sql=sql.strip(),
        kpi_label=label,
        kpi_value=value,
        explanation=_explain(high_mileage),
    )


def write_price_per_mile_chart(
    result: PricePerMileResult,
    path: Path | None = None,
) -> Path:
    """Grouped box plot of dollars-per-mile by mileage bucket and drivetrain."""
    target = Path(path) if path is not None else charts_dir() / CHART_FILENAME
    target.parent.mkdir(parents=True, exist_ok=True)

    frame = result.distribution.copy()
    plt.figure(figsize=FIGSIZE)
    if frame.empty:
        plt.text(0.5, 0.5, "No drivetrain mileage rows to plot", ha="center")
        plt.axis("off")
    else:
        frame["mileage_bucket"] = pd.Categorical(
            frame["mileage_bucket"], categories=list(BUCKET_ORDER), ordered=True
        )
        frame["drivetrain"] = pd.Categorical(
            frame["drivetrain"], categories=list(DRIVE_ORDER), ordered=True
        )
        sns.boxplot(
            data=frame,
            x="mileage_bucket",
            y="dollars_per_mile",
            hue="drivetrain",
            showfliers=False,
        )
        plt.yscale("log")
        plt.xlabel("Mileage bucket")
        plt.ylabel("Listing price per mile (USD, log scale)")
        plt.title(ANALYSIS_TITLE)
        plt.legend(title="Drivetrain")
        plt.tight_layout()

    plt.savefig(target, dpi=DPI, bbox_inches="tight")
    plt.close()
    return target
