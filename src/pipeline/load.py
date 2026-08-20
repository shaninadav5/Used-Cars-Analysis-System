"""Chunked load of cleaned listings into an in-process DuckDB file.

Source rows are read in bounded chunks so a ~1.5 GB CSV never has to fit in
memory (research.md R7). Every column is read as text and converted by
``clean.coerce_types``, which keeps production input identical to the strings
the cleaning tests use and avoids pandas inferring different dtypes for the
same column in different chunks.

``description`` is skipped by the parser rather than dropped afterwards, so the
largest field is never materialised at all.
"""

from __future__ import annotations

import zipfile
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path
from typing import IO, Iterator

import duckdb
import pandas as pd

from src.common.paths import LISTINGS_TABLE, duckdb_path
from src.pipeline.clean import EXCLUDED_COLUMNS, CleanStats, clean_chunk

DEFAULT_CHUNKSIZE = 100_000


@dataclass(frozen=True)
class LoadResult:
    """What one load did, for the validation report."""

    source: Path
    rows_read: int = 0
    clean_stats: CleanStats = field(default_factory=CleanStats)
    cross_chunk_exact_duplicates: int = 0
    cross_chunk_duplicate_ids: int = 0
    rows_loaded: int = 0
    chunks: int = 0


def _wanted_column(name: str) -> bool:
    return name not in EXCLUDED_COLUMNS


def _largest_csv_member(archive: zipfile.ZipFile) -> zipfile.ZipInfo:
    members = [
        info
        for info in archive.infolist()
        if not info.is_dir() and info.filename.lower().endswith(".csv")
    ]
    if not members:
        raise ValueError("The archive contains no .csv file")

    return max(members, key=lambda info: info.file_size)


def read_chunks(source: Path, chunksize: int = DEFAULT_CHUNKSIZE) -> Iterator[pd.DataFrame]:
    """Yield raw chunks from a .csv, .csv.gz, or .zip source.

    A zip may hold several files, so the largest CSV member is used and streamed
    rather than extracted, which avoids writing a second copy to disk.
    """
    if source.suffix.lower() == ".zip":
        with zipfile.ZipFile(source) as archive:
            member = _largest_csv_member(archive)
            with archive.open(member) as stream:
                yield from _read_stream(stream, chunksize)
        return

    yield from _read_stream(source, chunksize)


def _read_stream(source: Path | IO[bytes], chunksize: int) -> Iterator[pd.DataFrame]:
    reader = pd.read_csv(
        source,
        chunksize=chunksize,
        dtype=str,
        usecols=_wanted_column,
        low_memory=False,
    )
    with closing(reader):
        yield from reader


def _replace_table(connection: duckdb.DuckDBPyConnection, table: str) -> None:
    connection.execute(f'DROP TABLE IF EXISTS "{table}"')


def _append(
    connection: duckdb.DuckDBPyConnection,
    table: str,
    frame: pd.DataFrame,
    first: bool,
) -> None:
    connection.register("chunk", frame)
    try:
        if first:
            connection.execute(f'CREATE TABLE "{table}" AS SELECT * FROM chunk')
        else:
            connection.execute(f'INSERT INTO "{table}" SELECT * FROM chunk')
    finally:
        connection.unregister("chunk")


def _count(connection: duckdb.DuckDBPyConnection, table: str) -> int:
    return int(connection.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0])


def deduplicate_across_chunks(
    connection: duckdb.DuckDBPyConnection, table: str = LISTINGS_TABLE
) -> tuple[int, int]:
    """Remove duplicates that chunked cleaning could not see.

    Cleaning only ever holds one chunk, so two copies of a listing in different
    chunks both survive until every row shares one table.

    Returns:
        How many rows the exact-duplicate pass and the id pass each removed.
    """
    before = _count(connection, table)

    connection.execute(
        f'CREATE OR REPLACE TABLE "{table}" AS SELECT DISTINCT * FROM "{table}"'
    )
    after_exact = _count(connection, table)

    columns = [row[0] for row in connection.execute(f'DESCRIBE "{table}"').fetchall()]
    if "id" in columns:
        # PARTITION BY groups every NULL id together, so null ids are exempted
        # explicitly rather than collapsed into a single row.
        connection.execute(
            f"""
            CREATE OR REPLACE TABLE "{table}" AS
            SELECT * EXCLUDE (_row_in_id)
            FROM (
                SELECT *, row_number() OVER (PARTITION BY id ORDER BY rowid) AS _row_in_id
                FROM "{table}"
            )
            WHERE id IS NULL OR _row_in_id = 1
            """
        )
    after_ids = _count(connection, table)

    return before - after_exact, after_exact - after_ids


def load_csv_to_duckdb(
    source: Path,
    database: Path | None = None,
    chunksize: int = DEFAULT_CHUNKSIZE,
    table: str = LISTINGS_TABLE,
) -> LoadResult:
    """Clean ``source`` chunk by chunk into ``table``, replacing what was there.

    The table is dropped up front so running the pipeline twice cannot
    double-load.
    """
    target = Path(database) if database is not None else duckdb_path()
    target.parent.mkdir(parents=True, exist_ok=True)

    rows_read = 0
    chunks = 0
    totals = CleanStats()
    columns: list[str] | None = None

    with closing(duckdb.connect(str(target))) as connection:
        _replace_table(connection, table)

        for raw_chunk in read_chunks(source, chunksize):
            rows_read += len(raw_chunk)
            cleaned, stats = clean_chunk(raw_chunk)
            totals = totals + stats

            if cleaned.empty:
                continue

            if columns is None:
                columns = list(cleaned.columns)
            else:
                cleaned = cleaned.reindex(columns=columns)

            _append(connection, table, cleaned, first=chunks == 0)
            chunks += 1

        if chunks == 0:
            # Nothing survived cleaning; leave an empty table so validation can
            # report a row count of zero instead of failing on a missing table.
            _append(
                connection,
                table,
                pd.DataFrame(columns=columns or ["id", "price", "year", "manufacturer"]),
                first=True,
            )
            exact_duplicates = duplicate_ids = 0
        else:
            exact_duplicates, duplicate_ids = deduplicate_across_chunks(
                connection, table
            )

        rows_loaded = _count(connection, table)

    return LoadResult(
        source=source,
        rows_read=rows_read,
        clean_stats=totals,
        cross_chunk_exact_duplicates=exact_duplicates,
        cross_chunk_duplicate_ids=duplicate_ids,
        rows_loaded=rows_loaded,
        chunks=chunks,
    )
