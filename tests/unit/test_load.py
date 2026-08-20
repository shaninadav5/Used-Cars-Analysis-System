"""Loader tests against a tiny DuckDB file. No full dataset, no network."""

import zipfile
from contextlib import closing
from pathlib import Path

import duckdb
import pytest

from src.common.paths import LISTINGS_TABLE
from src.pipeline.load import (
    LoadResult,
    load_csv_to_duckdb,
    read_chunks,
)

HEADER = "id,price,year,manufacturer,odometer,description,state"


def csv_file(tmp_path, *rows, name="vehicles.csv"):
    path = tmp_path / name
    path.write_text("\n".join([HEADER, *rows]) + "\n")
    return path


def row(id_="1", price="10000", year="2014", manufacturer="ford", odometer="85000",
        description="a long ad body", state="ca"):
    return ",".join([id_, price, year, manufacturer, odometer, description, state])


def query(database, sql):
    with closing(duckdb.connect(str(database))) as connection:
        return connection.execute(sql).fetchall()


def load(tmp_path, source, **kwargs):
    return load_csv_to_duckdb(source, database=tmp_path / "warehouse.duckdb", **kwargs)


def test_clean_rows_reach_the_table(tmp_path):
    source = csv_file(tmp_path, row(id_="1"), row(id_="2"))

    result = load(tmp_path, source)

    assert result.rows_read == 2
    assert result.rows_loaded == 2
    assert query(tmp_path / "warehouse.duckdb", f'SELECT count(*) FROM "{LISTINGS_TABLE}"') == [(2,)]


def test_description_is_never_loaded(tmp_path):
    source = csv_file(tmp_path, row())

    load(tmp_path, source)

    columns = [
        name
        for name, *_ in query(tmp_path / "warehouse.duckdb", f'DESCRIBE "{LISTINGS_TABLE}"')
    ]
    assert "description" not in columns
    assert "price" in columns


def test_cleaning_rules_apply_during_load(tmp_path):
    source = csv_file(
        tmp_path,
        row(id_="1", price="0"),
        row(id_="2", price="3600028000"),
        row(id_="3", manufacturer=""),
        row(id_="4"),
    )

    result = load(tmp_path, source)

    assert result.rows_read == 4
    assert result.rows_loaded == 1
    assert result.clean_stats.non_positive_price == 1
    assert result.clean_stats.price_above_ceiling == 1
    assert result.clean_stats.missing_required == 1


def test_every_row_survives_a_multi_chunk_load(tmp_path):
    source = csv_file(tmp_path, *(row(id_=str(index)) for index in range(1, 8)))

    result = load(tmp_path, source, chunksize=2)

    assert result.chunks == 4
    assert result.rows_loaded == 7


def test_whole_and_decimal_prices_survive_separate_chunks(tmp_path):
    """A whole-number chunk must not create a BIGINT column the next chunk breaks."""
    source = csv_file(
        tmp_path,
        row(id_="1", price="10000"),
        row(id_="2", price="10000.50"),
    )

    result = load(tmp_path, source, chunksize=1)

    assert result.rows_loaded == 2
    prices = query(
        tmp_path / "warehouse.duckdb", f'SELECT price FROM "{LISTINGS_TABLE}" ORDER BY price'
    )
    assert prices == [(10000.0,), (10000.5,)]


def test_rerunning_replaces_instead_of_appending(tmp_path):
    source = csv_file(tmp_path, row(id_="1"), row(id_="2"))

    load(tmp_path, source)
    second = load(tmp_path, source)

    assert second.rows_loaded == 2


def test_duplicate_ids_across_chunk_boundaries_are_removed(tmp_path):
    """Chunked cleaning cannot see these; the SQL pass must."""
    source = csv_file(
        tmp_path,
        row(id_="9", state="ca"),
        row(id_="9", state="tx"),
    )

    result = load(tmp_path, source, chunksize=1)

    assert result.cross_chunk_duplicate_ids == 1
    assert result.rows_loaded == 1


def test_exact_duplicates_across_chunk_boundaries_are_removed(tmp_path):
    source = csv_file(tmp_path, row(id_=""), row(id_=""))

    result = load(tmp_path, source, chunksize=1)

    assert result.cross_chunk_exact_duplicates == 1
    assert result.rows_loaded == 1


def test_rows_without_an_id_are_kept_across_chunks(tmp_path):
    source = csv_file(
        tmp_path,
        row(id_="", state="ca"),
        row(id_="", state="tx"),
        row(id_="", state="ny"),
    )

    result = load(tmp_path, source, chunksize=1)

    assert result.rows_loaded == 3
    assert result.cross_chunk_duplicate_ids == 0


def test_a_zip_source_is_streamed_without_extracting(tmp_path):
    inner = csv_file(tmp_path, row(id_="1"), row(id_="2"), name="inner.csv")
    archive = tmp_path / "vehicles.zip"
    with zipfile.ZipFile(archive, "w") as zipped:
        zipped.write(inner, arcname="vehicles.csv")
    inner.unlink()

    result = load(tmp_path, archive)

    assert result.rows_loaded == 2


def test_the_largest_csv_in_a_zip_is_used(tmp_path):
    small = csv_file(tmp_path, row(id_="1"), name="small.csv")
    big = csv_file(tmp_path, *(row(id_=str(i)) for i in range(1, 6)), name="big.csv")
    archive = tmp_path / "vehicles.zip"
    with zipfile.ZipFile(archive, "w") as zipped:
        zipped.write(small, arcname="sample.csv")
        zipped.write(big, arcname="vehicles.csv")

    result = load(tmp_path, archive)

    assert result.rows_read == 5


def test_a_zip_without_a_csv_is_an_error(tmp_path):
    archive = tmp_path / "vehicles.zip"
    with zipfile.ZipFile(archive, "w") as zipped:
        zipped.writestr("readme.txt", "no data here")

    with pytest.raises(ValueError, match="no .csv"):
        load(tmp_path, archive)


def test_a_source_with_no_usable_rows_leaves_an_empty_table(tmp_path):
    source = csv_file(tmp_path, row(price="0"), row(price="-1"))

    result = load(tmp_path, source)

    assert result.rows_loaded == 0
    assert query(tmp_path / "warehouse.duckdb", f'SELECT count(*) FROM "{LISTINGS_TABLE}"') == [(0,)]


def test_types_are_converted_in_the_table(tmp_path):
    source = csv_file(tmp_path, row(price="10000", year="2014", odometer="85000"))

    load(tmp_path, source)

    types = dict(
        (name, kind)
        for name, kind, *_ in query(
            tmp_path / "warehouse.duckdb", f'DESCRIBE "{LISTINGS_TABLE}"'
        )
    )
    assert types["price"] == "DOUBLE"
    assert types["year"] == "BIGINT"
    assert types["state"] == "VARCHAR"


def test_read_chunks_respects_the_chunk_size(tmp_path):
    source = csv_file(tmp_path, *(row(id_=str(index)) for index in range(1, 6)))

    sizes = [len(chunk) for chunk in read_chunks(source, chunksize=2)]

    assert sizes == [2, 2, 1]


def test_read_chunks_excludes_description(tmp_path):
    source = csv_file(tmp_path, row())

    chunk = next(read_chunks(source, chunksize=10))

    assert "description" not in chunk.columns


def test_result_defaults_are_empty():
    source = Path("vehicles.csv")

    result = LoadResult(source=source)

    assert result.rows_read == 0
    assert result.rows_loaded == 0
    assert result.clean_stats.rows_in == 0
    assert result.source == source
