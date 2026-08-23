"""Component 1 entry point: acquire, load, validate.

Every stage is injectable so the orchestration can be tested without a dataset,
a network, or a real DuckDB file. The exit code is the contract with Compose:

* 0 — loaded and every validation check passed
* 1 — loaded but at least one check failed
* 2 — no dataset to load

A failed validation still writes the report, because the report is how you find
out what went wrong.
"""

from __future__ import annotations

import sys
from contextlib import closing
from pathlib import Path
from typing import Callable, TextIO

import duckdb

from src.common.paths import LISTINGS_TABLE, duckdb_path, ensure_dirs
from src.pipeline.acquire import (
    Acquisition,
    DatasetUnavailableError,
    acquire_dataset,
)
from src.pipeline.load import LoadResult, load_csv_to_duckdb
from src.pipeline.validate import (
    MIN_ROWS,
    ValidationReport,
    render_report,
    validate,
    write_report,
)

EXIT_OK = 0
EXIT_VALIDATION_FAILED = 1
EXIT_NO_DATASET = 2

SOURCE_LABELS = {
    "local_file": (
        "Existing local file (with automatic fallback and support for the Kaggle API)"
    ),
    "kaggle_api": (
        "Kaggle API download (with automatic fallback to a local file)"
    ),
}


def run_pipeline(
    *,
    acquirer: Callable[[], Acquisition] = acquire_dataset,
    loader: Callable[..., LoadResult] = load_csv_to_duckdb,
    validator: Callable[..., ValidationReport] = validate,
    database: Path | None = None,
    table: str = LISTINGS_TABLE,
    min_rows: int = MIN_ROWS,
    report_path: Path | None = None,
    stream: TextIO | None = None,
) -> int:
    """Run the pipeline end to end and return the process exit code."""
    out = sys.stdout if stream is None else stream

    def say(text: str = "") -> None:
        print(text, file=out)

    ensure_dirs()

    say("[1/3] Acquiring dataset")
    try:
        acquisition = acquirer()
    except DatasetUnavailableError as error:
        say(str(error))
        return EXIT_NO_DATASET

    for line in acquisition.log:
        say(f"  {line}")

    say("[2/3] Loading into DuckDB")
    target = duckdb_path() if database is None else Path(database)
    load = loader(acquisition.path, database=target, table=table)
    say(f"  Read {load.rows_read:,} rows in {load.chunks} chunk(s)")
    say(f"  Loaded {load.rows_loaded:,} rows into {target}")

    say("[3/3] Validating")
    with closing(duckdb.connect(str(target))) as connection:
        validation = validator(connection, table=table, min_rows=min_rows)

    source_label = SOURCE_LABELS.get(acquisition.source.value, acquisition.source.value)
    written = write_report(
        render_report(validation, load, source_label, acquisition.log),
        report_path,
    )

    for check in validation.checks:
        say(f"  {'PASS' if check.passed else 'FAIL'}  {check.name}: {check.detail}")

    say()
    say(validation.summary)
    say(f"Report: {written}")

    return EXIT_OK if validation.passed else EXIT_VALIDATION_FAILED


def main() -> int:
    return run_pipeline()
