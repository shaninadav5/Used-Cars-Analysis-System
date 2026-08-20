"""Orchestration tests. Every stage is a fake: no dataset, no network."""

from pathlib import Path

import pytest

from src.common import paths
from src.pipeline.acquire import Acquisition, DatasetUnavailableError, Source
from src.pipeline.clean import CleanStats
from src.pipeline.load import LoadResult
from src.pipeline.runner import (
    EXIT_NO_DATASET,
    EXIT_OK,
    EXIT_VALIDATION_FAILED,
    run_pipeline,
)
from src.pipeline.validate import Check, ValidationReport


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.setenv(paths.DATA_DIR_ENV, str(tmp_path / "data"))
    monkeypatch.setenv(paths.REPORTS_DIR_ENV, str(tmp_path / "reports"))
    return tmp_path


def fake_acquisition(source=Source.LOCAL_FILE):
    return Acquisition(
        Path("data/raw/vehicles.csv"),
        source,
        ("A dataset file is already present, so the download was skipped.",),
    )


def fake_load(source, database=None, table=None):
    return LoadResult(
        source=source,
        rows_read=400_000,
        clean_stats=CleanStats(rows_in=400_000, non_positive_price=20_000, rows_out=380_000),
        rows_loaded=380_000,
        chunks=4,
    )


def passing_report(connection=None, table=None, min_rows=None):
    return ValidationReport(
        checks=(Check("row count", True, "380,000 rows loaded (minimum 300,000)"),),
        row_count=380_000,
        price_min=500.0,
        price_max=250_000.0,
    )


def failing_report(connection=None, table=None, min_rows=None):
    return ValidationReport(
        checks=(
            Check("row count", True, "12 rows loaded"),
            Check("price ceiling", False, "maximum price 3,600,028,000.00"),
        ),
        row_count=12,
        price_min=1.0,
        price_max=3_600_028_000.0,
    )


def run(**overrides):
    options = {
        "acquirer": fake_acquisition,
        "loader": fake_load,
        "validator": passing_report,
    }
    options.update(overrides)
    return run_pipeline(**options)


def test_a_clean_run_exits_zero(workspace, capsys):
    assert run() == EXIT_OK
    assert "Validation passed" in capsys.readouterr().out


def test_a_failed_check_exits_non_zero(workspace):
    assert run(validator=failing_report) == EXIT_VALIDATION_FAILED


def test_a_failed_check_still_writes_the_report(workspace):
    """The report is the only record of what went wrong, so failure must keep it."""
    run(validator=failing_report)

    text = paths.validation_report_path().read_text(encoding="utf-8")
    assert "**Result:** FAIL" in text
    assert "price ceiling" in text


def test_a_missing_dataset_exits_two_without_loading(workspace, capsys):
    def unavailable():
        raise DatasetUnavailableError("No dataset available. Fill data/raw/.")

    def loader_must_not_run(*args, **kwargs):
        raise AssertionError("loading must not start without a dataset")

    code = run(acquirer=unavailable, loader=loader_must_not_run)

    assert code == EXIT_NO_DATASET
    assert "No dataset available" in capsys.readouterr().out
    assert not paths.validation_report_path().exists()


def test_the_loader_is_given_the_acquired_file(workspace):
    seen = {}

    def loader(source, database=None, table=None):
        seen["source"] = source
        seen["database"] = database
        return fake_load(source)

    run(loader=loader)

    assert seen["source"] == Path("data/raw/vehicles.csv")
    assert seen["database"] == paths.duckdb_path()


def test_validation_reads_the_database_the_loader_wrote(workspace):
    """A validator pointed at a different file would pass on stale data."""
    database = workspace / "custom" / "warehouse.duckdb"
    database.parent.mkdir(parents=True)
    seen = {}

    def loader(source, database=None, table=None):
        seen["database"] = database
        return fake_load(source)

    run(loader=loader, database=database)

    assert seen["database"] == database
    assert database.exists()


def test_the_report_names_the_acquisition_source(workspace):
    run(acquirer=lambda: fake_acquisition(Source.KAGGLE_API))

    text = paths.validation_report_path().read_text(encoding="utf-8")
    assert "Kaggle API download" in text


def test_the_console_output_walks_the_three_stages(workspace, capsys):
    run()

    out = capsys.readouterr().out
    assert "[1/3] Acquiring dataset" in out
    assert "[2/3] Loading into DuckDB" in out
    assert "[3/3] Validating" in out


def test_each_check_is_printed_with_its_result(workspace, capsys):
    run(validator=failing_report)

    out = capsys.readouterr().out
    assert "PASS  row count" in out
    assert "FAIL  price ceiling" in out


def test_the_acquisition_log_is_printed(workspace, capsys):
    run()

    assert "already present" in capsys.readouterr().out
