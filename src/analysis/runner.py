"""Component 2 entry point: run five analyses and write the Markdown report.

Exit codes:

* 0 — report and charts written
* 2 — no DuckDB warehouse (run the pipeline first)
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import TextIO

import duckdb

from src.analysis.report import generate_report
from src.common.messages import PIPELINE_NOT_RUN
from src.common.paths import duckdb_path, ensure_dirs

EXIT_OK = 0
EXIT_NO_WAREHOUSE = 2


def run_analysis(
    *,
    database: Path | None = None,
    report_path: Path | None = None,
    stream: TextIO | None = None,
) -> int:
    """Run the analyses and return the process exit code."""
    out = sys.stdout if stream is None else stream

    def say(text: str = "") -> None:
        print(text, file=out)

    ensure_dirs()
    target = Path(database) if database is not None else duckdb_path()
    if not target.is_file():
        say(PIPELINE_NOT_RUN)
        return EXIT_NO_WAREHOUSE

    say("Running five original analyses")
    with duckdb.connect(str(target), read_only=True) as connection:
        written = generate_report(connection, report_path=report_path)
    say(f"Wrote {written}")
    return EXIT_OK
