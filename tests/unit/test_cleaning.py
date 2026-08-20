import pandas as pd
import pytest

from src.pipeline.clean import (
    MAX_PRICE,
    CleanStats,
    clean_chunk,
    coerce_types,
    count_missing_ids,
    drop_duplicate_ids,
    drop_exact_duplicates,
    drop_excluded_columns,
    drop_missing_required,
    drop_non_positive_price,
    drop_price_above_ceiling,
    max_model_year,
    normalize_text,
)


def listing(**overrides):
    """One valid raw listing row; override fields to make it interesting."""
    row = {
        "id": 1,
        "price": "10000",
        "year": "2014",
        "manufacturer": "ford",
        "odometer": "85000",
        "posting_date": "2021-04-04T03:21:11-0600",
        "state": "ca",
    }
    row.update(overrides)
    return row


def frame(*rows):
    return pd.DataFrame(list(rows))


def test_price_at_or_below_zero_is_dropped():
    data = coerce_types(frame(listing(price="0"), listing(price="-500"), listing()))

    kept, dropped = drop_non_positive_price(data)

    assert dropped == 2
    assert kept["price"].tolist() == [10000.0]


def test_price_filter_keeps_every_positive_price():
    data = coerce_types(frame(listing(price="1"), listing(price="99999")))

    kept, dropped = drop_non_positive_price(data)

    assert dropped == 0
    assert len(kept) == 2


def test_prices_above_the_ceiling_are_dropped():
    data = coerce_types(
        frame(listing(price="3600028000"), listing(price="1234567890"), listing())
    )

    kept, dropped = drop_price_above_ceiling(data)

    assert dropped == 2
    assert kept["price"].tolist() == [10000.0]


def test_a_price_exactly_at_the_ceiling_is_kept():
    data = coerce_types(frame(listing(price=str(MAX_PRICE))))

    kept, dropped = drop_price_above_ceiling(data)

    assert dropped == 0
    assert kept["price"].tolist() == [float(MAX_PRICE)]


def test_a_price_one_dollar_over_the_ceiling_is_dropped():
    data = coerce_types(frame(listing(price=str(MAX_PRICE + 1))))

    _, dropped = drop_price_above_ceiling(data)

    assert dropped == 1


def test_ceiling_and_non_positive_prices_are_counted_separately():
    _, stats = clean_chunk(
        frame(
            listing(id=1, price="0"),
            listing(id=2, price="3600028000"),
            listing(id=3),
        )
    )

    assert stats.non_positive_price == 1
    assert stats.price_above_ceiling == 1
    assert stats.rows_out == 1


def test_identical_dealer_listings_are_not_deduplicated():
    """Several real cars can share model, year, price, and region."""
    cleaned, stats = clean_chunk(
        frame(
            listing(id=1, url="https://example.com/a"),
            listing(id=2, url="https://example.com/b"),
            listing(id=3, url="https://example.com/c"),
        )
    )

    assert stats.exact_duplicates == 0
    assert stats.duplicate_ids == 0
    assert len(cleaned) == 3


def test_missing_ids_are_counted_and_kept():
    cleaned, stats = clean_chunk(
        frame(
            listing(id=None, url="https://example.com/a"),
            listing(id=None, url="https://example.com/b"),
            listing(id=5),
        )
    )

    assert stats.missing_ids == 2
    assert len(cleaned) == 3


def test_byte_identical_rows_without_ids_are_still_exact_duplicates():
    """No id to compare, but every column matches, so one copy is a scraper artifact."""
    cleaned, stats = clean_chunk(frame(listing(id=None), listing(id=None)))

    assert stats.exact_duplicates == 1
    assert stats.missing_ids == 1
    assert len(cleaned) == 1


def test_missing_ids_count_is_zero_when_every_row_has_one():
    _, stats = clean_chunk(frame(listing(id=1), listing(id=2)))

    assert stats.missing_ids == 0


def test_count_missing_ids_treats_an_absent_column_as_all_missing():
    data = pd.DataFrame([{"price": 100.0, "year": 2000, "manufacturer": "kia"}])

    assert count_missing_ids(data) == 1


@pytest.mark.parametrize("column", ["price", "year", "manufacturer"])
def test_rows_missing_a_required_field_are_dropped(column):
    data = coerce_types(normalize_text(frame(listing(**{column: None}), listing())))

    kept, dropped = drop_missing_required(data)

    assert dropped == 1
    assert len(kept) == 1


def test_optional_nulls_are_kept():
    data = coerce_types(frame(listing(odometer=None, state=None)))

    kept, dropped = drop_missing_required(data)

    assert dropped == 0
    assert len(kept) == 1
    assert pd.isna(kept["odometer"].iloc[0])


def test_whitespace_only_text_counts_as_missing():
    data = normalize_text(frame(listing(manufacturer="   "), listing()))

    kept, dropped = drop_missing_required(data)

    assert dropped == 1
    assert kept["manufacturer"].tolist() == ["ford"]


def test_text_values_are_trimmed():
    data = normalize_text(frame(listing(manufacturer="  ford  ")))

    assert data["manufacturer"].tolist() == ["ford"]


def test_exact_duplicate_rows_are_dropped():
    data = frame(listing(), listing(), listing(id=2))

    kept, dropped = drop_exact_duplicates(data)

    assert dropped == 1
    assert len(kept) == 2


def test_repeated_ids_keep_the_first_occurrence():
    data = frame(
        listing(id=7, price="10000"),
        listing(id=7, price="20000"),
        listing(id=8),
    )

    kept, dropped = drop_duplicate_ids(data)

    assert dropped == 1
    assert kept["price"].tolist() == ["10000", "10000"]


def test_rows_without_an_id_are_not_treated_as_duplicates():
    data = frame(listing(id=None), listing(id=None), listing(id=3))

    kept, dropped = drop_duplicate_ids(data)

    assert dropped == 0
    assert len(kept) == 3


@pytest.mark.parametrize("column", ["price", "odometer", "lat", "long"])
def test_numeric_columns_are_always_float_even_when_every_value_is_whole(column):
    """Otherwise one chunk creates a BIGINT column and the next inserts DOUBLE."""
    data = coerce_types(frame(listing(**{column: "10000"})))

    assert data[column].dtype == "float64"


def test_unparseable_numbers_become_null():
    data = coerce_types(frame(listing(price="abc", odometer="n/a")))

    assert pd.isna(data["price"].iloc[0])
    assert pd.isna(data["odometer"].iloc[0])


def test_year_becomes_a_nullable_integer():
    data = coerce_types(frame(listing(year="2014"), listing(year=None)))

    assert data["year"].dtype == "Int64"
    assert data["year"].tolist()[0] == 2014
    assert pd.isna(data["year"].tolist()[1])


@pytest.mark.parametrize("value", ["2014.7", "2014.5", 2015.5])
def test_fractional_years_are_treated_as_missing_not_rounded(value):
    """A fractional year is not a model year; inventing one would fabricate data."""
    data = coerce_types(frame(listing(year=value)))

    assert pd.isna(data["year"].iloc[0])


@pytest.mark.parametrize("value", ["1899", "3000", "0"])
def test_years_outside_the_plausible_range_are_treated_as_missing(value):
    data = coerce_types(frame(listing(year=value)))

    assert pd.isna(data["year"].iloc[0])


def test_a_year_too_large_for_an_integer_does_not_crash_the_run():
    data = coerce_types(frame(listing(year="1e20"), listing()))

    assert pd.isna(data["year"].iloc[0])
    assert data["year"].iloc[1] == 2014


@pytest.mark.parametrize("value", ["1900", "2014", 2014.0])
def test_whole_years_in_range_survive_unchanged(value):
    data = coerce_types(frame(listing(year=value)))

    assert data["year"].iloc[0] == int(float(value))


def test_next_model_year_is_accepted():
    upcoming = max_model_year()

    data = coerce_types(frame(listing(year=str(upcoming))))

    assert data["year"].iloc[0] == upcoming


def test_invalid_year_drops_the_row_in_clean_chunk():
    cleaned, stats = clean_chunk(frame(listing(id=1, year="2014.7"), listing(id=2)))

    assert stats.missing_required == 1
    assert len(cleaned) == 1
    assert cleaned["id"].tolist() == [2]


def test_posting_date_is_parsed_as_utc():
    data = coerce_types(
        frame(
            listing(posting_date="2021-04-04T03:21:11-0600"),
            listing(posting_date="2021-05-01T10:00:00+0000"),
        )
    )

    parsed = data["posting_date"]

    assert str(parsed.dtype) == "datetime64[ns, UTC]"
    assert parsed.iloc[0].hour == 9


def test_unparseable_dates_become_null():
    data = coerce_types(frame(listing(posting_date="not a date")))

    assert pd.isna(data["posting_date"].iloc[0])


def test_description_is_not_loaded():
    data = drop_excluded_columns(frame(listing(description="a very long ad body")))

    assert "description" not in data.columns


def test_missing_optional_columns_are_tolerated():
    data = pd.DataFrame([{"price": "100", "year": "2000", "manufacturer": "kia"}])

    cleaned, stats = clean_chunk(data)

    assert stats.rows_out == 1
    assert cleaned["price"].tolist() == [100.0]


def test_clean_chunk_coerces_before_dropping_missing_values():
    """A price of "abc" must be dropped, not loaded as a null."""
    cleaned, stats = clean_chunk(frame(listing(price="abc"), listing()))

    assert stats.missing_required == 1
    assert cleaned["price"].notna().all()
    assert len(cleaned) == 1


def test_clean_chunk_reports_each_rule_separately():
    cleaned, stats = clean_chunk(
        frame(
            listing(id=1),
            listing(id=1),
            listing(id=2, price="0"),
            listing(id=3, manufacturer=None),
            listing(id=4),
        )
    )

    assert stats.rows_in == 5
    assert stats.exact_duplicates == 1
    assert stats.non_positive_price == 1
    assert stats.missing_required == 1
    assert stats.rows_out == 2
    assert stats.rows_dropped == 3
    assert len(cleaned) == 2


def test_clean_chunk_resets_the_index():
    cleaned, _ = clean_chunk(frame(listing(price="0"), listing(id=2)))

    assert cleaned.index.tolist() == [0]


def test_stats_sum_across_chunks():
    total = CleanStats(
        rows_in=10, non_positive_price=2, price_above_ceiling=1, missing_ids=4, rows_out=7
    ) + CleanStats(
        rows_in=5,
        non_positive_price=1,
        missing_required=1,
        price_above_ceiling=2,
        missing_ids=1,
        rows_out=1,
    )

    assert total.rows_in == 15
    assert total.non_positive_price == 3
    assert total.price_above_ceiling == 3
    assert total.missing_required == 1
    assert total.missing_ids == 5
    assert total.rows_out == 8
    assert total.rows_dropped == 7
