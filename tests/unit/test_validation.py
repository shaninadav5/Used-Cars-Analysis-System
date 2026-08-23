"""Validation tests on small in-memory tables. No dataset, no network."""

from pathlib import Path

import duckdb
import pytest

from src.common import messages, paths
from src.pipeline.clean import CleanStats
from src.pipeline.load import LoadResult
from src.pipeline.validate import (
    MIN_ROWS,
    Check,
    ValidationReport,
    render_report,
    validate,
    write_report,
)

TABLE = paths.LISTINGS_TABLE


@pytest.fixture
def connection():
    with duckdb.connect(":memory:") as con:
        yield con


def build_table(connection, rows=1, price=10000.0, year=2014, manufacturer="ford"):
    connection.execute(
        f"""
        CREATE OR REPLACE TABLE "{TABLE}" AS
        SELECT
            i AS id,
            CAST(? AS DOUBLE) AS price,
            CAST(? AS BIGINT) AS year,
            CAST(? AS VARCHAR) AS manufacturer,
            CAST(85000 AS DOUBLE) AS odometer,
            CAST('2021-04-04 09:21:11+00' AS TIMESTAMP WITH TIME ZONE) AS posting_date
        FROM range(?) t(i)
        """,
        [price, year, manufacturer, rows],
    )


def check(report, name):
    return next(item for item in report.checks if item.name == name)


def test_a_healthy_table_passes_every_check(connection):
    build_table(connection, rows=MIN_ROWS)

    report = validate(connection)

    assert report.passed
    assert report.exit_code == 0
    assert report.failures == ()


def test_too_few_rows_fails_and_sets_a_non_zero_exit_code(connection):
    build_table(connection, rows=10)

    report = validate(connection)

    assert not report.passed
    assert report.exit_code == 1
    assert "row count" in report.failures
    assert "10 rows loaded" in check(report, "row count").detail


def test_the_row_count_threshold_is_inclusive(connection):
    build_table(connection, rows=100)

    report = validate(connection, min_rows=100)

    assert check(report, "row count").passed


def test_a_zero_price_fails_the_floor_check(connection):
    build_table(connection, rows=100, price=0.0)

    report = validate(connection, min_rows=1)

    assert "price floor" in report.failures
    assert "$0.00" in check(report, "price floor").detail


def test_a_price_above_the_ceiling_fails(connection):
    build_table(connection, rows=100, price=3_600_028_000.0)

    report = validate(connection, min_rows=1)

    assert "price ceiling" in report.failures
    assert "$3,600,028,000" in check(report, "price ceiling").detail
    assert "$1,000,000" in check(report, "price ceiling").detail
    assert ".00" not in check(report, "price ceiling").detail


def test_nulls_in_a_key_column_fail_and_are_counted(connection):
    build_table(connection, rows=5)
    connection.execute(f'UPDATE "{TABLE}" SET manufacturer = NULL WHERE id < 2')

    report = validate(connection, min_rows=1)

    assert "key column nulls" in report.failures
    assert "manufacturer=2" in check(report, "key column nulls").detail


def test_a_wrong_column_type_fails(connection):
    connection.execute(
        f"""
        CREATE OR REPLACE TABLE "{TABLE}" AS
        SELECT 1 AS id, '10000' AS price, 2014 AS year, 'ford' AS manufacturer
        """
    )

    report = validate(connection, min_rows=1)

    assert "column types" in report.failures
    assert "price is VARCHAR" in check(report, "column types").detail
    assert "not numeric" in check(report, "price floor").detail


def test_an_empty_table_fails_without_crashing(connection):
    build_table(connection, rows=0)

    report = validate(connection)

    assert not report.passed
    assert report.row_count == 0
    assert "no rows to check" in check(report, "price floor").detail


def test_every_check_reports_a_detail(connection):
    build_table(connection, rows=3)

    report = validate(connection, min_rows=1)

    for item in report.checks:
        assert item.detail.strip()


def test_summary_uses_the_shared_pass_message(connection):
    build_table(connection, rows=5)

    report = validate(connection, min_rows=1)

    assert report.summary == messages.VALIDATION_PASSED.format(rows="5")


def test_summary_names_the_failing_checks(connection):
    build_table(connection, rows=1, price=-5.0)

    report = validate(connection, min_rows=99)

    assert report.summary.startswith("Validation FAILED")
    assert "row count" in report.summary
    assert "price floor" in report.summary


def sample_report(passed=True):
    return ValidationReport(
        checks=(
            Check("row count", passed, "350,000 rows loaded (minimum 300,000)"),
            Check("price floor", True, "minimum price $500.00 (must be > 0)"),
        ),
        row_count=350_000,
        price_min=500.0,
        price_max=250_000.0,
    )


def sample_load():
    return LoadResult(
        source=Path("data/raw/vehicles.csv"),
        rows_read=426_880,
        clean_stats=CleanStats(
            rows_in=426_880,
            missing_required=17_000,
            non_positive_price=32_000,
            price_above_ceiling=120,
            exact_duplicates=5,
            duplicate_ids=2,
            missing_ids=0,
            rows_out=377_753,
        ),
        cross_chunk_exact_duplicates=3,
        cross_chunk_duplicate_ids=1,
        rows_loaded=377_749,
        chunks=5,
    )


def test_report_documents_every_cleaning_rule():
    text = render_report(sample_report(), sample_load(), "local file")

    for label in (
        "Read from source",
        "missing price, year, or manufacturer",
        "price <= 0",
        r"price > \$1,000,000",
        "exact duplicates within a chunk",
        "repeated id within a chunk",
        "exact duplicates across chunks",
        "Loaded",
    ):
        assert label in text


def test_report_states_the_acquisition_source_and_log():
    text = render_report(
        sample_report(),
        sample_load(),
        "Kaggle API download (with automatic fallback to a local file)",
        ["No local dataset file; Kaggle credentials are set."],
    )

    assert "**Source:** Kaggle API download" in text
    assert "**Download status:**" in text
    assert "downloaded via the Kaggle API" in text
    assert "vehicles.csv" in text


def test_report_explains_local_file_skip_and_chunked_load():
    text = render_report(
        sample_report(),
        sample_load(),
        "Existing local file (with automatic fallback and support for the Kaggle API)",
        ["A dataset file is already present, so the download was skipped."],
    )

    assert "**Source:** Existing local file" in text
    assert "automatic fallback and support for the Kaggle API" in text
    assert "memory-efficient blocks" in text
    assert "download via the API was skipped" in text
    assert "**Using existing dataset file:**" in text


def test_report_explains_that_drop_counts_are_ordered():
    """Without this the table reads as source-level condition counts."""
    text = render_report(sample_report(), sample_load(), "local file")

    assert "first rule that dropped it" in text
    assert "## Data Cleaning & Filtering Process" in text
    assert "426,880 records" in text
    assert "350,000 records ready for database storage and analysis" in text
    assert "## Database Loading" in text
    assert "data/processed/vehicles.duckdb" in text
    assert "in-process connection" in text
    assert "## Post-Load Validation & Integrity Checks" in text
    assert "automated post-load checks" in text
    assert r"\$1,000,000" in text


def test_report_reports_rows_without_an_id():
    text = render_report(sample_report(), sample_load(), "local file")

    assert "Rows without an `id`" in text


def test_report_marks_overall_pass_and_fail():
    passed = render_report(sample_report(passed=True), sample_load(), "local file")
    failed = render_report(sample_report(passed=False), sample_load(), "local file")

    assert "**Result:** PASS" in passed
    assert passed.lstrip().startswith("> This is a final quality stamp")
    assert "**Result:** FAIL" in failed
    assert "final quality stamp" not in failed


def test_write_report_creates_the_reports_directory(tmp_path, monkeypatch):
    monkeypatch.setenv(paths.REPORTS_DIR_ENV, str(tmp_path / "reports"))

    written = write_report("# Pipeline validation\n")

    assert written == paths.validation_report_path()
    assert written.read_text(encoding="utf-8").startswith("# Pipeline validation")
