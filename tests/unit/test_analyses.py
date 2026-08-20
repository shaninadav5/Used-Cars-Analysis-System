"""Unit tests for analysis 1: minimum-price trough for older vehicles."""

import duckdb
import pandas as pd
import pytest

from src.analysis.price_per_mile import (
    ANALYSIS_TITLE as PRICE_PER_MILE_TITLE,
    HIGH_MILEAGE_BUCKET,
    compute_price_per_mile,
    high_mileage_sql,
    write_price_per_mile_chart,
)
from src.analysis.tipping_age import (
    ANALYSIS_TITLE,
    compute_tipping_points,
    trough_sql,
    write_tipping_chart,
)

TABLE = "listings"


@pytest.fixture
def connection():
    with duckdb.connect(":memory:") as con:
        yield con


def load_rows(connection, rows):
    frame = pd.DataFrame(rows)
    connection.register("raw", frame)
    connection.execute(f'CREATE OR REPLACE TABLE "{TABLE}" AS SELECT * FROM raw')
    connection.unregister("raw")


def test_a_u_shape_brand_is_a_collector_with_the_interior_trough(connection):
    rows = []
    for year, price in ((1990, 18000), (1995, 8000), (2000, 15000), (2005, 22000)):
        for i in range(5):
            rows.append(
                {
                    "manufacturer": "porsche",
                    "year": year,
                    "price": price + i,
                    "posting_date": "2021-05-01",
                }
            )
    load_rows(connection, rows)

    result = compute_tipping_points(connection, min_n=3, min_years=4)

    assert list(result.troughs["manufacturer"]) == ["porsche"]
    assert int(result.troughs["trough_year"].iloc[0]) == 1995
    assert int(result.troughs["trough_age"].iloc[0]) == 26


def test_a_brand_that_only_gets_cheaper_is_not_a_collector(connection):
    rows = []
    for year, price in ((1990, 4000), (1995, 8000), (2000, 14000), (2005, 22000)):
        for _ in range(5):
            rows.append(
                {
                    "manufacturer": "saturn",
                    "year": year,
                    "price": price,
                    "posting_date": "2021-05-01",
                }
            )
    load_rows(connection, rows)

    result = compute_tipping_points(connection, min_n=3, min_years=4)

    assert result.troughs.empty
    assert result.kpi_value == "0"


def test_a_cheap_cluster_in_the_newest_year_is_not_a_collector(connection):
    """2021 $200 ads are not a collector market even if older cars cost more."""
    rows = []
    for year, price in ((1990, 12000), (2000, 8000), (2010, 14000), (2021, 200)):
        for _ in range(5):
            rows.append(
                {
                    "manufacturer": "volkswagen",
                    "year": year,
                    "price": price,
                    "posting_date": "2021-05-01",
                }
            )
    load_rows(connection, rows)

    result = compute_tipping_points(connection, min_n=3, min_years=4, min_age=0)

    assert result.troughs.empty


def test_a_young_trough_is_rejected_even_if_the_curve_is_a_u(connection):
    rows = []
    for year, price in ((2016, 18000), (2018, 8000), (2019, 15000), (2020, 22000)):
        for _ in range(5):
            rows.append(
                {
                    "manufacturer": "tesla",
                    "year": year,
                    "price": price,
                    "posting_date": "2021-05-01",
                }
            )
    load_rows(connection, rows)

    result = compute_tipping_points(connection, min_n=3, min_years=4)

    assert result.troughs.empty


def test_sparse_years_are_excluded_by_the_sample_floor(connection):
    rows = []
    for year in (1990, 1995, 2000, 2005):
        count = 2 if year == 1995 else 5
        for _ in range(count):
            rows.append(
                {
                    "manufacturer": "porsche",
                    "year": year,
                    "price": 10000 if year != 1995 else 1000,
                    "posting_date": "2021-05-01",
                }
            )
    load_rows(connection, rows)

    result = compute_tipping_points(connection, min_n=3, min_years=4)

    assert result.troughs.empty


def test_the_sql_text_is_what_runs(connection):
    load_rows(
        connection,
        [{"manufacturer": "ford", "year": 2010, "price": 5000, "posting_date": None}],
    )
    sql = trough_sql(min_n=1, min_years=1)

    assert "median(price)" in sql
    assert "trough_year" in sql
    connection.execute(sql).fetchdf()


def test_chart_is_written_even_when_there_are_no_collectors(connection, tmp_path):
    load_rows(
        connection,
        [{"manufacturer": "ford", "year": 2010, "price": 5000, "posting_date": None}],
    )
    result = compute_tipping_points(connection, min_n=1, min_years=1)
    path = write_tipping_chart(result, tmp_path / "collector_tipping_age.png")

    assert path.exists()
    assert path.stat().st_size > 0


def test_explanation_names_the_trough(connection):
    rows = []
    for year, price in ((1988, 20000), (1994, 7000), (2000, 16000), (2008, 25000)):
        for _ in range(4):
            rows.append(
                {
                    "manufacturer": "chevrolet",
                    "year": year,
                    "price": price,
                    "posting_date": "2021-04-01",
                }
            )
    load_rows(connection, rows)

    result = compute_tipping_points(connection, min_n=3, min_years=4)

    assert "start getting more expensive" in result.explanation
    assert "1994" in result.explanation
    assert "chevrolet" in result.explanation


def test_the_analysis_title_names_the_turn_from_depreciation_to_appreciation():
    assert "Depreciation to Appreciation" in ANALYSIS_TITLE
    assert "Minimum-Price Trough" in ANALYSIS_TITLE
    assert "Older Vehicles" in ANALYSIS_TITLE


def _ppm_rows(drive, odometer, price, n=5):
    return [
        {"drive": drive, "odometer": odometer, "price": price}
        for _ in range(n)
    ]


def test_zero_and_huge_odometers_are_dropped(connection):
    rows = _ppm_rows("fwd", 80000, 8000)
    rows += _ppm_rows("fwd", 0, 8000)
    rows += _ppm_rows("fwd", 900_000, 8000)
    load_rows(connection, rows)

    result = compute_price_per_mile(connection)

    assert len(result.distribution) == 5
    assert (result.distribution["dollars_per_mile"] == 8000 / 80000).all()


def test_awd_is_grouped_with_4wd(connection):
    rows = _ppm_rows("awd", 180000, 18000)
    rows += _ppm_rows("4wd", 180000, 18000)
    load_rows(connection, rows)

    result = compute_price_per_mile(connection)

    assert set(result.high_mileage["drivetrain"]) == {"4WD"}
    assert int(result.high_mileage["n"].iloc[0]) == 10


def test_high_mileage_kpi_compares_4wd_to_fwd(connection):
    rows = _ppm_rows("4wd", 180000, 18000, n=6)
    rows += _ppm_rows("fwd", 180000, 9000, n=6)
    load_rows(connection, rows)

    result = compute_price_per_mile(connection)

    assert HIGH_MILEAGE_BUCKET in result.kpi_label
    assert "4WD" in result.kpi_value
    assert "FWD" in result.kpi_value
    assert "%" in result.kpi_value
    four = float(
        result.high_mileage.loc[
            result.high_mileage["drivetrain"] == "4WD", "median_dpm"
        ].iloc[0]
    )
    fwd = float(
        result.high_mileage.loc[
            result.high_mileage["drivetrain"] == "FWD", "median_dpm"
        ].iloc[0]
    )
    assert four == pytest.approx(18000 / 180000)
    assert fwd == pytest.approx(9000 / 180000)


def test_low_mileage_rows_do_not_enter_the_kpi(connection):
    rows = _ppm_rows("4wd", 20000, 40000)
    rows += _ppm_rows("fwd", 180000, 9000)
    load_rows(connection, rows)

    result = compute_price_per_mile(connection)

    assert list(result.high_mileage["drivetrain"]) == ["FWD"]


def test_price_per_mile_sql_is_what_runs(connection):
    load_rows(connection, _ppm_rows("fwd", 160000, 8000, n=1))
    sql = high_mileage_sql()

    assert "price / odometer" in sql
    assert "150k+" in sql
    connection.execute(sql).fetchdf()


def test_price_per_mile_chart_is_written(connection, tmp_path):
    load_rows(connection, _ppm_rows("fwd", 160000, 8000))
    result = compute_price_per_mile(connection)
    path = write_price_per_mile_chart(result, tmp_path / "price_per_mile.png")

    assert path.exists()
    assert path.stat().st_size > 0


def test_price_per_mile_title_matches_the_frozen_name():
    assert PRICE_PER_MILE_TITLE == "Price-per-Mile by Drivetrain"
