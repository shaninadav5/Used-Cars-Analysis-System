from pathlib import Path

import pytest

from src.common import messages, paths


@pytest.fixture
def temp_paths(tmp_path, monkeypatch):
    """Redirect every location into a temp directory."""
    monkeypatch.setenv(paths.DATA_DIR_ENV, str(tmp_path / "data"))
    monkeypatch.setenv(paths.REPORTS_DIR_ENV, str(tmp_path / "reports"))
    monkeypatch.delenv(paths.DUCKDB_PATH_ENV, raising=False)
    return tmp_path


def test_defaults_are_relative_to_working_directory(monkeypatch):
    for name in (paths.DATA_DIR_ENV, paths.REPORTS_DIR_ENV, paths.DUCKDB_PATH_ENV):
        monkeypatch.delenv(name, raising=False)

    assert paths.raw_dir() == Path("data/raw")
    assert paths.processed_dir() == Path("data/processed")
    assert paths.duckdb_path() == Path("data/processed/vehicles.duckdb")
    assert paths.reports_dir() == Path("reports")
    assert paths.validation_report_path() == Path("reports/pipeline_validation.md")
    assert paths.analysis_report_path() == Path("reports/original_analysis.md")
    assert paths.last_insights_path() == Path("reports/last_insights.json")


def test_env_overrides_redirect_data_and_reports(temp_paths):
    assert paths.raw_dir() == temp_paths / "data" / "raw"
    assert paths.duckdb_path() == temp_paths / "data" / "processed" / "vehicles.duckdb"
    assert paths.validation_report_path() == (
        temp_paths / "reports" / "pipeline_validation.md"
    )


def test_duckdb_path_override_wins_over_data_dir(temp_paths, monkeypatch):
    explicit = temp_paths / "elsewhere" / "warehouse.duckdb"
    monkeypatch.setenv(paths.DUCKDB_PATH_ENV, str(explicit))

    assert paths.duckdb_path() == explicit


def test_ensure_dirs_creates_every_write_location(temp_paths):
    paths.ensure_dirs()

    for directory in (
        paths.raw_dir(),
        paths.processed_dir(),
        paths.reports_dir(),
        paths.charts_dir(),
    ):
        assert directory.is_dir()


def test_ensure_dirs_is_idempotent(temp_paths):
    paths.ensure_dirs()
    paths.ensure_dirs()

    assert paths.raw_dir().is_dir()


def test_find_raw_files_returns_empty_when_directory_missing(temp_paths):
    assert paths.find_raw_files() == []


def test_find_raw_files_ignores_empty_and_unrelated_files(temp_paths):
    paths.ensure_dirs()
    raw = paths.raw_dir()
    (raw / "vehicles.csv").write_text("price\n100\n")
    (raw / "truncated.zip").write_bytes(b"")
    (raw / "notes.txt").write_text("not a dataset")

    found = paths.find_raw_files()

    assert [path.name for path in found] == ["vehicles.csv"]


def test_find_raw_files_prefers_the_largest_candidate(temp_paths):
    paths.ensure_dirs()
    raw = paths.raw_dir()
    (raw / "sample.csv").write_text("price\n1\n")
    (raw / "vehicles.csv").write_text("price\n" + "1\n" * 500)

    found = paths.find_raw_files()

    assert [path.name for path in found] == ["vehicles.csv", "sample.csv"]


def test_dataset_not_found_message_names_the_directory_and_variables():
    text = messages.DATASET_NOT_FOUND

    assert "data/raw/" in text
    assert "KAGGLE_API_TOKEN" in text


@pytest.mark.parametrize(
    ("template", "field"),
    [
        (messages.KAGGLE_DOWNLOAD_FAILED, "reason"),
        (messages.USING_LOCAL_FILE, "path"),
        (messages.USING_KAGGLE_DOWNLOAD, "path"),
        (messages.VALIDATION_PASSED, "rows"),
        (messages.VALIDATION_FAILED, "failures"),
    ],
)
def test_message_templates_format_with_their_placeholder(template, field):
    rendered = template.format(**{field: "X"})

    assert "X" in rendered
    assert "{" not in rendered
