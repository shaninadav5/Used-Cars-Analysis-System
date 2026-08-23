"""Unit tests for analysis 1: minimum-price trough for older vehicles."""

import duckdb
import pandas as pd
import pytest

from src.analysis.title_mismatch import (
    ANALYSIS_TITLE as MISMATCH_TITLE,
    compute_title_mismatch,
    kpi_sql as mismatch_kpi_sql,
    write_title_mismatch_chart,
)
from src.analysis.dealer_owner import (
    ANALYSIS_TITLE as DEALER_OWNER_TITLE,
    EXPLANATION as DEALER_OWNER_EXPLANATION,
    compute_dealer_owner,
    dealer_tax_sql,
    write_dealer_owner_chart,
)
from src.analysis.price_per_mile import (
    ANALYSIS_TITLE as PRICE_PER_MILE_TITLE,
    EXPLANATION as PRICE_PER_MILE_EXPLANATION,
    HIGH_MILEAGE_BUCKET,
    compute_price_per_mile,
    high_mileage_sql,
    write_price_per_mile_chart,
)
from src.analysis.state_premium import (
    ANALYSIS_TITLE as STATE_PREMIUM_TITLE,
    compute_state_premium,
    premium_sql,
    write_state_premium_chart,
)
from src.analysis.tipping_age import (
    ANALYSIS_TITLE,
    EXPLANATION,
    MAX_CHART_BRANDS,
    chart_manufacturers,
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


def test_chart_includes_the_latest_trough_brand_not_only_the_earliest():
    """Porsche is the latest KPI brand; the old head(8) cut it off the plot."""
    troughs = pd.DataFrame(
        {
            "manufacturer": [f"brand{i}" for i in range(MAX_CHART_BRANDS)] + ["porsche"],
            "trough_year": list(range(1980, 1980 + MAX_CHART_BRANDS)) + [2005],
            "trough_median": [5000] * (MAX_CHART_BRANDS + 1),
        }
    )

    brands = chart_manufacturers(troughs)

    assert "porsche" in brands
    assert brands[-1] == "porsche"
    assert len(brands) == MAX_CHART_BRANDS
    assert "brand0" in brands


def test_chart_is_written_even_when_there_are_no_collectors(connection, tmp_path):
    load_rows(
        connection,
        [{"manufacturer": "ford", "year": 2010, "price": 5000, "posting_date": None}],
    )
    result = compute_tipping_points(connection, min_n=1, min_years=1)
    path = write_tipping_chart(result, tmp_path / "collector_tipping_age.png")

    assert path.exists()
    assert path.stat().st_size > 0


def test_explanation_includes_trough_facts_and_the_collector_asset_writeup(
    connection,
):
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
    assert result.explanation.endswith(EXPLANATION)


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
    assert "highest value retention" in result.kpi_value
    assert "Key Delta" in result.kpi_value
    assert "\\text{mi}" in result.kpi_value
    assert "\n\n" in result.kpi_value
    assert result.explanation == PRICE_PER_MILE_EXPLANATION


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


def _f150(state, year, odometer, price, model="f-150", n=4):
    return [
        {
            "manufacturer": "ford",
            "model": model,
            "state": state,
            "year": year,
            "odometer": odometer,
            "price": price,
        }
        for _ in range(n)
    ]


def test_f150_name_variants_match_and_f250_does_not(connection):
    rows = _f150("CA", 2018, 60000, 30000, model="f-150")
    rows += _f150("CA", 2018, 60000, 30000, model="f150 lariat")
    rows += _f150("CA", 2018, 60000, 30000, model="F 150")
    rows += _f150("CA", 2018, 60000, 99999, model="f-250")
    load_rows(connection, rows)

    result = compute_state_premium(connection, min_n=3)

    assert list(result.states["state"]) == ["CA"]
    assert int(result.states["n"].iloc[0]) == 12


def test_same_year_and_mileage_price_gap_is_the_premium(connection):
    rows = _f150("CA", 2018, 60000, 40000, n=5)
    rows += _f150("TX", 2018, 60000, 30000, n=5)
    load_rows(connection, rows)

    result = compute_state_premium(connection, min_n=3)
    by_state = {
        row.state: float(row.median_premium)
        for row in result.states.itertuples(index=False)
    }

    assert by_state["CA"] == pytest.approx(40000 / 35000 - 1)
    assert by_state["TX"] == pytest.approx(30000 / 35000 - 1)
    assert "CA" in result.kpi_value
    assert "+" in result.kpi_value


def test_mix_of_new_and_old_trucks_is_not_a_raw_state_average(connection):
    """CA lists only new trucks, TX only old ones; within each cell they match."""
    rows = _f150("CA", 2019, 20000, 45000, n=5)
    rows += _f150("TX", 2010, 180000, 15000, n=5)
    load_rows(connection, rows)

    result = compute_state_premium(connection, min_n=3)

    assert result.states["median_premium"].abs().max() == pytest.approx(0.0)


def test_states_below_the_sample_floor_are_omitted(connection):
    rows = _f150("CA", 2018, 60000, 30000, n=5)
    rows += _f150("WY", 2018, 60000, 50000, n=2)
    load_rows(connection, rows)

    result = compute_state_premium(connection, min_n=4)

    assert list(result.states["state"]) == ["CA"]


def test_state_premium_sql_is_what_runs(connection):
    load_rows(connection, _f150("CA", 2018, 60000, 30000, n=1))
    sql = premium_sql(min_n=1)

    assert "f150%" in sql
    assert "national_cell_median" in sql
    connection.execute(sql).fetchdf()


def test_state_premium_chart_is_written(connection, tmp_path):
    load_rows(connection, _f150("CA", 2018, 60000, 40000) + _f150("TX", 2018, 60000, 30000))
    result = compute_state_premium(connection, min_n=3)
    path = write_state_premium_chart(result, tmp_path / "state_premium.png")

    assert path.exists()
    assert path.stat().st_size > 0


def test_state_premium_title_matches_the_frozen_name():
    assert STATE_PREMIUM_TITLE == "State Model Premium"


def _listing(url, price, condition=None, n=4):
    return [{"url": url, "price": price, "condition": condition} for _ in range(n)]


def test_cto_and_ctd_are_read_from_the_url(connection):
    rows = _listing("https://x.craigslist.org/cto/d/car/1.html", 10000, "good")
    rows += _listing("https://x.craigslist.org/ctd/d/car/2.html", 13000, "good")
    load_rows(connection, rows)

    result = compute_dealer_owner(connection, min_n=3)
    tax = float(result.taxes["dealer_tax"].iloc[0])

    assert tax == pytest.approx(13000 / 10000 - 1)
    assert result.kpi_value.startswith("+")


def test_missing_condition_is_kept_as_its_own_group(connection):
    rows = _listing("https://x.craigslist.org/cto/d/a/1.html", 8000, None)
    rows += _listing("https://x.craigslist.org/ctd/d/a/2.html", 12000, None)
    rows += _listing("https://x.craigslist.org/cto/d/a/3.html", 8000, "")
    load_rows(connection, rows)

    result = compute_dealer_owner(connection, min_n=3)

    assert list(result.taxes["condition_label"]) == ["missing"]


def test_a_url_that_is_neither_cto_nor_ctd_is_ignored(connection):
    rows = _listing("https://x.craigslist.org/cto/d/a/1.html", 10000, "good")
    rows += _listing("https://x.craigslist.org/ctd/d/a/2.html", 12000, "good")
    rows += _listing("https://example.com/other/1.html", 99999, "good")
    load_rows(connection, rows)

    result = compute_dealer_owner(connection, min_n=3)

    assert int(result.medians["n"].sum()) == 8


def test_dealer_tax_averages_only_conditions_with_both_sides(connection):
    rows = _listing("https://x.craigslist.org/cto/d/a/1.html", 10000, "good")
    rows += _listing("https://x.craigslist.org/ctd/d/a/2.html", 15000, "good")
    rows += _listing("https://x.craigslist.org/ctd/d/a/3.html", 40000, "excellent")
    load_rows(connection, rows)

    result = compute_dealer_owner(connection, min_n=3)

    assert list(result.taxes["condition_label"]) == ["good"]
    assert "excellent" not in result.kpi_value


def test_dealer_owner_sql_is_what_runs(connection):
    load_rows(
        connection,
        _listing("https://x.craigslist.org/cto/d/a/1.html", 10000, "good", n=1),
    )
    sql = dealer_tax_sql(min_n=1)

    assert "/ctd/" in sql
    assert "/cto/" in sql
    assert "missing" in sql
    connection.execute(sql).fetchdf()


def test_dealer_owner_chart_is_written(connection, tmp_path):
    rows = _listing("https://x.craigslist.org/cto/d/a/1.html", 10000, "good")
    rows += _listing("https://x.craigslist.org/ctd/d/a/2.html", 13000, "good")
    load_rows(connection, rows)
    result = compute_dealer_owner(connection, min_n=3)
    path = write_dealer_owner_chart(result, tmp_path / "dealer.png")

    assert path.exists()
    assert path.stat().st_size > 0


def test_dealer_owner_title_matches_the_frozen_name():
    assert DEALER_OWNER_TITLE == "Dealer vs. Owner Price Gap"


def test_dealer_owner_explanation_says_the_tax_is_not_uniform(connection):
    rows = _listing("https://x.craigslist.org/cto/d/a/1.html", 10000, "good")
    rows += _listing("https://x.craigslist.org/ctd/d/a/2.html", 13000, "good")
    load_rows(connection, rows)

    result = compute_dealer_owner(connection, min_n=3)

    assert result.explanation == DEALER_OWNER_EXPLANATION
    assert "not uniform" in result.explanation
    assert "Good" in result.explanation
    assert "Missing" in result.explanation


def _mismatch_row(manufacturer, condition, title_status, price=10000, n=4):
    return [
        {
            "manufacturer": manufacturer,
            "condition": condition,
            "title_status": title_status,
            "price": price,
        }
        for _ in range(n)
    ]


def test_salvage_listed_as_excellent_counts_as_a_mismatch(connection):
    rows = _mismatch_row("ford", "excellent", "clean", n=8)
    rows += _mismatch_row("ford", "excellent", "salvage", n=2)
    load_rows(connection, rows)

    result = compute_title_mismatch(connection, min_n=3)

    assert result.kpi_value.startswith("20.00%")
    assert "2 of 10" in result.kpi_value.replace(",", "")
    assert "cross-tabulation" in result.explanation
    assert "20.00%" in result.explanation
    assert "2 out of 10" in result.explanation.replace(",", "")
    assert "ford" in result.explanation.lower()
    assert "KPI" in result.explanation


def test_salvage_listed_as_new_counts_as_a_mismatch(connection):
    rows = _mismatch_row("ford", "new", "clean", n=8)
    rows += _mismatch_row("ford", "new", "salvage", n=2)
    load_rows(connection, rows)

    result = compute_title_mismatch(connection, min_n=3)

    assert int(result.kpi_row["mismatch_n"].iloc[0]) == 2
    assert result.kpi_value.startswith("20.00%")
    assert "new" in mismatch_kpi_sql()


def test_parts_only_excellent_counts_as_a_mismatch(connection):
    rows = _mismatch_row("honda", "excellent", "clean", n=8)
    rows += _mismatch_row("honda", "excellent", "parts only", n=2)
    load_rows(connection, rows)

    result = compute_title_mismatch(connection, min_n=3)
    mismatch_n = int(result.kpi_row["mismatch_n"].iloc[0])

    assert mismatch_n == 2
    assert result.kpi_value.startswith("20.00%")
    assert "parts only" in mismatch_kpi_sql()


def test_rebuilt_like_new_counts_and_missing_condition_does_not(connection):
    rows = _mismatch_row("toyota", "like new", "rebuilt", n=4)
    rows += _mismatch_row("toyota", "like new", "clean", n=6)
    rows += _mismatch_row("toyota", None, "salvage", n=20)
    load_rows(connection, rows)

    result = compute_title_mismatch(connection, min_n=3)
    premium_n = int(result.kpi_row["premium_n"].iloc[0])
    mismatch_n = int(result.kpi_row["mismatch_n"].iloc[0])

    assert premium_n == 10
    assert mismatch_n == 4


def test_clean_excellent_is_not_suspicious(connection):
    load_rows(connection, _mismatch_row("honda", "excellent", "clean", n=8))

    result = compute_title_mismatch(connection, min_n=3)

    assert int(result.kpi_row["mismatch_n"].iloc[0]) == 0
    assert result.kpi_value.startswith("0.00%")


def test_mismatch_sql_is_what_runs(connection):
    load_rows(connection, _mismatch_row("ford", "excellent", "clean", n=1))
    sql = mismatch_kpi_sql()

    assert "salvage" in sql
    assert "rebuilt" in sql
    assert "parts only" in sql
    assert "excellent" in sql
    assert "'new'" in sql
    connection.execute(sql).fetchdf()


def test_mismatch_chart_is_written(connection, tmp_path):
    load_rows(
        connection,
        _mismatch_row("ford", "excellent", "clean")
        + _mismatch_row("ford", "excellent", "salvage"),
    )
    result = compute_title_mismatch(connection, min_n=3)
    path = write_title_mismatch_chart(result, tmp_path / "mismatch.png")

    assert path.exists()
    assert path.stat().st_size > 0


def test_mismatch_title_matches_the_frozen_name():
    assert MISMATCH_TITLE == "Title-Condition Mismatch Analysis"
