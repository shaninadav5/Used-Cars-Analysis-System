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
        Check("price floor", minimum > 0, f"minimum price {minimum:,.2f} (must be > 0)"),
        Check(
            "price ceiling",
            maximum <= MAX_PRICE,
            f"maximum price {maximum:,.2f} (must be <= {MAX_PRICE:,})",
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
        (f"Dropped: price > {MAX_PRICE:,}", stats.price_above_ceiling),
        ("Dropped: exact duplicates within a chunk", stats.exact_duplicates),
        ("Dropped: repeated id within a chunk", stats.duplicate_ids),
        ("Removed: exact duplicates across chunks", load.cross_chunk_exact_duplicates),
        ("Removed: repeated id across chunks", load.cross_chunk_duplicate_ids),
        ("Loaded", validation.row_count),
    ]

    lines = [
        "# Pipeline validation",
        "",
        f"**Generated:** {generated}",
        f"**Result:** {'PASS' if validation.passed else 'FAIL'}",
        "",
        "## Acquisition",
        "",
        f"- Source: {acquisition_source}",
        f"- File: `{load.source}`",
        f"- Chunks processed: {load.chunks}",
    ]
    lines.extend(f"- {entry}" for entry in acquisition_log)

    lines += [
        "",
        "## Rows",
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
        "## Checks",
        "",
        "| Check | Result | Detail |",
        "| --- | --- | --- |",
    ]
    lines.extend(
        f"| {check.name} | {'PASS' if check.passed else 'FAIL'} | {check.detail} |"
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
