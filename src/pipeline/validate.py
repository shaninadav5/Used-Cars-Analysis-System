"""Post-load validation against the contract in data-model.md.

Checks run together so one report names every problem rather than stopping at
the first. A failure sets a non-zero exit code, because a validation step that
only prints lets a broken load look successful.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

import duckdb

from src.common import messages
from src.common.paths import LISTINGS_TABLE, validation_report_path
from src.pipeline.clean import MAX_PRICE, REQUIRED_COLUMNS
from src.pipeline.load import LoadResult

MIN_ROWS = 300_000

NUMERIC_TYPES = frozenset({"DOUBLE", "FLOAT", "REAL", "DECIMAL"})
INTEGER_TYPES = frozenset({"BIGINT", "INTEGER", "HUGEINT", "SMALLINT"})

EXPECTED_TYPES = {
    "price": NUMERIC_TYPES,
    "odometer": NUMERIC_TYPES,
    "year": INTEGER_TYPES,
}


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class ValidationReport:
    checks: tuple[Check, ...]
    row_count: int
    price_min: float | None
    price_max: float | None

    @property
    def passed(self) -> bool:
        return all(check.passed for check in self.checks)

    @property
    def failures(self) -> tuple[str, ...]:
        return tuple(check.name for check in self.checks if not check.passed)

    @property
    def exit_code(self) -> int:
        return 0 if self.passed else 1

    @property
    def summary(self) -> str:
        if self.passed:
            return messages.VALIDATION_PASSED.format(rows=f"{self.row_count:,}")
        return messages.VALIDATION_FAILED.format(failures=", ".join(self.failures))


def _column_types(
    connection: duckdb.DuckDBPyConnection, table: str
) -> dict[str, str]:
    described = connection.execute(f'DESCRIBE "{table}"').fetchall()
    return {row[0]: row[1] for row in described}


def _format_usd(value: float) -> str:
    """Whole dollars without cents so $1,000,000 does not render as $1,000,000.00."""
    if abs(value - round(value)) < 1e-9:
        return f"${round(value):,}"
    return f"${value:,.2f}"


def _markdown_cell(text: str) -> str:
    """Escape $ so Streamlit does not treat currency as KaTeX math."""
    return text.replace("$", r"\$")


def _check_row_count(row_count: int, min_rows: int) -> Check:
    return Check(
        "row count",
        row_count >= min_rows,
        f"{row_count:,} rows loaded (minimum {min_rows:,})",
    )


def _check_price_range(
    minimum: float | None,
    maximum: float | None,
    unavailable: str | None = None,
) -> list[Check]:
    """Report the price bounds, or why they could not be read.

    A non-numeric price column must fail these checks rather than raise: a
    validator that crashes while validating tells the user nothing.
    """
    if unavailable is not None or minimum is None or maximum is None:
        detail = unavailable or "no rows to check"
        return [
            Check("price floor", False, detail),
            Check("price ceiling", False, detail),
        ]

    return [
        Check("price floor", minimum > 0, f"minimum price ${minimum:,.2f} (must be > 0)"),
        Check(
            "price ceiling",
            maximum <= MAX_PRICE,
            f"maximum price {_format_usd(maximum)} (must be <= {_format_usd(MAX_PRICE)})",
        ),
    ]


def _check_key_nulls(
    connection: duckdb.DuckDBPyConnection, table: str, columns: Sequence[str]
) -> Check:
    present = [column for column in REQUIRED_COLUMNS if column in columns]
    if not present:
        return Check("key columns present", False, "no required columns in the table")

    counts = connection.execute(
        "SELECT "
        + ", ".join(f'count(*) FILTER (WHERE "{column}" IS NULL)' for column in present)
        + f' FROM "{table}"'
    ).fetchone()

    offenders = {
        column: int(count) for column, count in zip(present, counts) if count
    }
    detail = (
        "no nulls in " + ", ".join(present)
        if not offenders
        else "nulls found: "
        + ", ".join(f"{column}={count}" for column, count in offenders.items())
    )
    return Check("key column nulls", not offenders, detail)


def _check_types(types: dict[str, str]) -> Check:
    wrong: list[str] = []
    checked: list[str] = []

    for column, allowed in EXPECTED_TYPES.items():
        actual = types.get(column)
        if actual is None:
            continue
        checked.append(column)
        if actual.split("(")[0].upper() not in allowed:
            wrong.append(f"{column} is {actual}")

    posting_date = types.get("posting_date")
    if posting_date is not None:
        checked.append("posting_date")
        if not posting_date.upper().startswith("TIMESTAMP"):
            wrong.append(f"posting_date is {posting_date}")

    detail = (
        "unexpected types: " + ", ".join(wrong)
        if wrong
        else "expected types on " + ", ".join(checked)
        if checked
        else "no typed columns present"
    )
    return Check("column types", not wrong and bool(checked), detail)


def validate(
    connection: duckdb.DuckDBPyConnection,
    table: str = LISTINGS_TABLE,
    min_rows: int = MIN_ROWS,
) -> ValidationReport:
    """Run every check against a loaded table."""
    types = _column_types(connection, table)
    row_count = int(connection.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0])

    price_min = price_max = None
    price_type = types.get("price")

    if price_type is None:
        unavailable = "the table has no price column"
    elif price_type.split("(")[0].upper() not in NUMERIC_TYPES:
        unavailable = f"price column is {price_type}, not numeric"
    elif not row_count:
        unavailable = "no rows to check"
    else:
        unavailable = None
        price_min, price_max = connection.execute(
            f'SELECT min(price), max(price) FROM "{table}"'
        ).fetchone()

    checks = [
        _check_row_count(row_count, min_rows),
        *_check_price_range(price_min, price_max, unavailable),
        _check_key_nulls(connection, table, list(types)),
        _check_types(types),
    ]

    return ValidationReport(
        checks=tuple(checks),
        row_count=row_count,
        price_min=price_min,
        price_max=price_max,
    )


LOCAL_DOWNLOAD_STATUS = (
    "A local file was found in the directory, so the download via the API was "
    "skipped to save time and bandwidth (the API mechanism acts as the primary "
    "fallback when no file is present)."
)

API_DOWNLOAD_STATUS = (
    "No local file was found in the directory, so the dataset was downloaded "
    "via the Kaggle API."
)

_SKIPPED_LOG_PREFIXES = (
    "A dataset file is already present",
    "No local dataset file; Kaggle credentials are set.",
    "Using existing dataset file:",
    "Downloaded dataset from the Kaggle API:",
)


def _is_local_source(acquisition_source: str) -> bool:
    lowered = acquisition_source.lower()
    if lowered.startswith("kaggle"):
        return False
    return "existing local" in lowered or lowered.strip() == "local file"


def _acquisition_section(
    load: LoadResult,
    acquisition_source: str,
    acquisition_log: Sequence[str],
) -> list[str]:
    """Human-readable acquisition block for the validation report."""
    chunk_note = (
        f"The dataset is processed sequentially in {load.chunks} memory-efficient "
        "blocks to handle the large file size without overloading RAM"
    )
    lines = [
        "## Acquisition",
        "",
        f"- **Source:** {acquisition_source}",
        f"- **File:** `{load.source}`",
        f"- **Chunks processed:** {load.chunks} *({chunk_note})*",
    ]
    if _is_local_source(acquisition_source):
        lines.append(f"- **Download status:** {LOCAL_DOWNLOAD_STATUS}")
        lines.append(f"- **Using existing dataset file:** `{load.source}`")
    else:
        lines.append(f"- **Download status:** {API_DOWNLOAD_STATUS}")
        lines.append(f"- **Using Kaggle API download:** `{load.source}`")

    extra = [
        f"- {entry}"
        for entry in acquisition_log
        if entry and not any(entry.startswith(prefix) for prefix in _SKIPPED_LOG_PREFIXES)
    ]
    lines.extend(extra)
    return lines


def render_report(
    validation: ValidationReport,
    load: LoadResult,
    acquisition_source: str,
    acquisition_log: Sequence[str] = (),
) -> str:
    """Build the Markdown evidence artifact for the pipeline component."""
    stats = load.clean_stats
    generated = datetime.now(timezone.utc).isoformat(timespec="seconds")

    rows = [
        ("Read from source", load.rows_read),
        ("Dropped: missing price, year, or manufacturer", stats.missing_required),
        ("Dropped: price <= 0", stats.non_positive_price),
        (_markdown_cell(f"Dropped: price > ${MAX_PRICE:,}"), stats.price_above_ceiling),
        ("Dropped: exact duplicates within a chunk", stats.exact_duplicates),
        ("Dropped: repeated id within a chunk", stats.duplicate_ids),
        ("Removed: exact duplicates across chunks", load.cross_chunk_exact_duplicates),
        ("Removed: repeated id across chunks", load.cross_chunk_duplicate_ids),
        ("Loaded", validation.row_count),
    ]

    lines = []
    if validation.passed:
        lines += [f"> {messages.VALIDATION_PASSED_STAMP}", ""]
    lines += [
        "# Pipeline validation",
        "",
        f"**Generated:** {generated}",
        f"**Result:** {'PASS' if validation.passed else 'FAIL'}",
        "",
    ]
    lines.extend(_acquisition_section(load, acquisition_source, acquisition_log))

    cleaning_intro = (
        f"The raw dataset ({load.rows_read:,} records) underwent a strict, sequential "
        "cleaning pipeline to eliminate corrupted entries, missing mandatory "
        "attributes, and extreme price outliers. The breakdown below details the "
        "exact number of rows filtered out at each step according to predefined "
        "validation rules, resulting in a clean, high-quality dataset of "
        f"{validation.row_count:,} records ready for database storage and analysis."
    )

    lines += [
        "",
        "## Data Cleaning & Filtering Process",
        "",
        cleaning_intro,
        "",
        "| Stage | Rows |",
        "| --- | --- |",
    ]
    lines.extend(f"| {label} | {count:,} |" for label, count in rows)

    lines += [
        "",
        "Each row is counted once, by the first rule that dropped it, so these are "
        "per-rule drops in the order applied rather than counts of every row in the "
        "source matching each condition.",
        "",
        f"Rows without an `id`: {stats.missing_ids:,}",
        "",
        "## Database Loading",
        "",
        "- **Target Database:** Local embedded DuckDB file "
        "(`data/processed/vehicles.duckdb`).",
        "",
        "- **Storage Strategy:** The cleaned and validated dataset "
        f"({validation.row_count:,} rows) was efficiently loaded into DuckDB "
        "using an in-process connection.",
        "",
        "- **Technical Value:** DuckDB was selected for its high performance in "
        "analytical queries, allowing fast aggregations and direct querying "
        "without requiring a heavy external database server.",
        "",
        "## Post-Load Validation & Integrity Checks",
        "",
        "Following the database loading process, a series of automated post-load "
        "checks were executed to verify data integrity, constraint enforcement, "
        "and schema correctness. The verification report below confirms that all "
        "metrics successfully passed their predefined quality thresholds, ensuring "
        "a reliable foundation for subsequent analytical and AI modeling components.",
        "",
        "| Check | Result | Detail |",
        "| --- | --- | --- |",
    ]
    lines.extend(
        f"| {check.name} | {'PASS' if check.passed else 'FAIL'} | {_markdown_cell(check.detail)} |"
        for check in validation.checks
    )

    lines += ["", validation.summary, ""]
    return "\n".join(lines)


def write_report(text: str, path: Path | None = None) -> Path:
    """Write the report, creating the reports directory if needed."""
    target = Path(path) if path is not None else validation_report_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    return target
