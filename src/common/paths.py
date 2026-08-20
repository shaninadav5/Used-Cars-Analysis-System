"""Filesystem locations shared by the pipeline, analysis, and Streamlit app.

Defaults are relative to the working directory, which resolves to the same
place on the host and inside the containers because Compose mounts ``./data``
and ``./reports`` under ``/app``. Every location is environment-overridable so
unit tests can redirect to a temporary directory.
"""

from __future__ import annotations

import os
from pathlib import Path

DATA_DIR_ENV = "UC_DATA_DIR"
REPORTS_DIR_ENV = "UC_REPORTS_DIR"
DUCKDB_PATH_ENV = "UC_DUCKDB_PATH"

DEFAULT_DATA_DIR = Path("data")
DEFAULT_REPORTS_DIR = Path("reports")

DUCKDB_FILENAME = "vehicles.duckdb"
VALIDATION_REPORT_FILENAME = "pipeline_validation.md"
ANALYSIS_REPORT_FILENAME = "original_analysis.md"
LAST_INSIGHTS_FILENAME = "last_insights.json"

LISTINGS_TABLE = "listings"

RAW_SUFFIXES = (".csv", ".zip", ".csv.gz")


def _env_path(name: str, default: Path) -> Path:
    value = os.environ.get(name)
    return Path(value) if value else default


def data_dir() -> Path:
    return _env_path(DATA_DIR_ENV, DEFAULT_DATA_DIR)


def raw_dir() -> Path:
    return data_dir() / "raw"


def processed_dir() -> Path:
    return data_dir() / "processed"


def duckdb_path() -> Path:
    return _env_path(DUCKDB_PATH_ENV, processed_dir() / DUCKDB_FILENAME)


def reports_dir() -> Path:
    return _env_path(REPORTS_DIR_ENV, DEFAULT_REPORTS_DIR)


def charts_dir() -> Path:
    return reports_dir() / "charts"


def validation_report_path() -> Path:
    return reports_dir() / VALIDATION_REPORT_FILENAME


def analysis_report_path() -> Path:
    return reports_dir() / ANALYSIS_REPORT_FILENAME


def last_insights_path() -> Path:
    return reports_dir() / LAST_INSIGHTS_FILENAME


def ensure_dirs() -> None:
    """Create every directory the components write to."""
    for directory in (raw_dir(), processed_dir(), reports_dir(), charts_dir()):
        directory.mkdir(parents=True, exist_ok=True)


def find_raw_files() -> list[Path]:
    """Raw dataset candidates, largest first.

    Ordering by size favors the full dataset when a directory holds several
    files. Empty files are skipped so a failed download is not mistaken for a
    usable dataset.
    """
    directory = raw_dir()
    if not directory.is_dir():
        return []

    candidates = [
        path
        for path in directory.iterdir()
        if path.is_file()
        and path.stat().st_size > 0
        and path.name.lower().endswith(RAW_SUFFIXES)
    ]
    return sorted(candidates, key=lambda path: path.stat().st_size, reverse=True)
