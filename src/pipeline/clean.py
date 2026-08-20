"""Cleaning rules for raw Craigslist listings.

Every rule is a pure function over a DataFrame that returns the cleaned frame
plus the number of rows it removed. Keeping them pure means each rule is
unit-testable on a handful of rows, and the drop counts can be summed across
chunks for ``reports/pipeline_validation.md``.

Type coercion runs before the missing-value rules on purpose: unparseable
values become null, so a single rule removes both blank fields and garbage
values instead of letting the latter reach DuckDB.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

import pandas as pd

REQUIRED_COLUMNS = ("price", "year", "manufacturer")
FLOAT_COLUMNS = ("price", "odometer", "lat", "long")
YEAR_COLUMNS = ("year",)
TIMESTAMP_COLUMNS = ("posting_date",)
EXCLUDED_COLUMNS = ("description",)
ID_COLUMN = "id"

MIN_MODEL_YEAR = 1900

# A Craigslist listing above this is a typo or a phone number, not a car price.
# Re-verified against the real price distribution during the first full run.
MAX_PRICE = 1_000_000

_NON_TEXT_COLUMNS = frozenset(FLOAT_COLUMNS + YEAR_COLUMNS + TIMESTAMP_COLUMNS)


@dataclass(frozen=True)
class CleanStats:
    """Row counts for one chunk, or for a whole run once summed."""

    rows_in: int = 0
    missing_required: int = 0
    non_positive_price: int = 0
    price_above_ceiling: int = 0
    exact_duplicates: int = 0
    duplicate_ids: int = 0
    missing_ids: int = 0
    rows_out: int = 0

    def __add__(self, other: "CleanStats") -> "CleanStats":
        return CleanStats(
            rows_in=self.rows_in + other.rows_in,
            missing_required=self.missing_required + other.missing_required,
            non_positive_price=self.non_positive_price + other.non_positive_price,
            price_above_ceiling=self.price_above_ceiling + other.price_above_ceiling,
            exact_duplicates=self.exact_duplicates + other.exact_duplicates,
            duplicate_ids=self.duplicate_ids + other.duplicate_ids,
            missing_ids=self.missing_ids + other.missing_ids,
            rows_out=self.rows_out + other.rows_out,
        )

    @property
    def rows_dropped(self) -> int:
        return self.rows_in - self.rows_out


def max_model_year() -> int:
    """Highest plausible model year: next year's models are already listed."""
    return datetime.now(timezone.utc).year + 1


def _coerce_model_year(values: pd.Series) -> pd.Series:
    """Accept whole years within a plausible range; everything else is missing.

    Rounding a fractional year would state a model year the listing never gave,
    and a value beyond 64-bit integer range would abort the cast mid-run. Both
    become null here and are then removed by the required-field rule.
    """
    numeric = pd.to_numeric(values, errors="coerce")
    is_whole = numeric == numeric.round()
    in_range = numeric.between(MIN_MODEL_YEAR, max_model_year())
    return numeric.where(is_whole & in_range).astype("Int64")


def _strip_value(value: object) -> object:
    """Trim strings and turn blank ones into nulls, leaving other types alone."""
    if isinstance(value, str):
        stripped = value.strip()
        return stripped if stripped else pd.NA
    return value


def drop_excluded_columns(frame: pd.DataFrame) -> pd.DataFrame:
    """Remove columns no component reads (``description``)."""
    present = [column for column in EXCLUDED_COLUMNS if column in frame.columns]
    return frame.drop(columns=present) if present else frame


def coerce_types(frame: pd.DataFrame) -> pd.DataFrame:
    """Convert numeric and timestamp columns, coercing bad values to null."""
    result = frame.copy()

    for column in FLOAT_COLUMNS:
        if column in result.columns:
            # float64 is forced, not inferred: to_numeric narrows an all-integral
            # chunk to int64, so one chunk would create a BIGINT column and the
            # next would try to insert DOUBLE values into it.
            numeric = pd.to_numeric(result[column], errors="coerce")
            result[column] = numeric.astype("float64")

    for column in YEAR_COLUMNS:
        if column in result.columns:
            result[column] = _coerce_model_year(result[column])

    for column in TIMESTAMP_COLUMNS:
        if column in result.columns:
            result[column] = pd.to_datetime(
                result[column], errors="coerce", utc=True, format="mixed"
            )

    return result


def normalize_text(frame: pd.DataFrame) -> pd.DataFrame:
    """Trim text columns so whitespace-only values count as missing."""
    result = frame.copy()

    for column in result.columns:
        if column in _NON_TEXT_COLUMNS or result[column].dtype != object:
            continue
        result[column] = result[column].map(_strip_value)

    return result


def drop_missing_required(frame: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Drop rows missing price, year, or manufacturer."""
    present = [column for column in REQUIRED_COLUMNS if column in frame.columns]
    if not present:
        return frame, 0

    kept = frame.dropna(subset=present)
    return kept, len(frame) - len(kept)


def drop_non_positive_price(frame: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Drop rows priced at or below zero.

    Null prices are also removed here, but ``drop_missing_required`` normally
    runs first so this rule reports only genuinely non-positive prices.
    """
    if "price" not in frame.columns:
        return frame, 0

    kept = frame[frame["price"] > 0]
    return kept, len(frame) - len(kept)


def drop_price_above_ceiling(frame: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Drop prices too high to be a real car listing.

    Counted separately from non-positive prices so the validation report can
    show that the ceiling is doing something defensible rather than quietly
    deleting rows.
    """
    if "price" not in frame.columns:
        return frame, 0

    kept = frame[frame["price"] <= MAX_PRICE]
    return kept, len(frame) - len(kept)


def drop_exact_duplicates(frame: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Drop rows identical across every column.

    Deliberately the only attribute-based rule. Matching on model, year, and
    price would delete genuine dealer listings of several identical cars.
    """
    kept = frame.drop_duplicates()
    return kept, len(frame) - len(kept)


def drop_duplicate_ids(frame: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Keep the first row per listing id, ignoring rows without one."""
    if ID_COLUMN not in frame.columns:
        return frame, 0

    ids = frame[ID_COLUMN]
    repeated = ids.notna() & ids.duplicated(keep="first")
    kept = frame[~repeated]
    return kept, int(repeated.sum())


def count_missing_ids(frame: pd.DataFrame) -> int:
    """Rows with no listing id. Reported, never a reason to drop a row."""
    if ID_COLUMN not in frame.columns:
        return len(frame)

    return int(frame[ID_COLUMN].isna().sum())


def clean_chunk(frame: pd.DataFrame) -> tuple[pd.DataFrame, CleanStats]:
    """Apply every rule in order to one chunk of raw listings.

    Duplicate removal only sees this chunk; cross-chunk duplicates are removed
    after load, once all rows share one table.
    """
    rows_in = len(frame)

    result = drop_excluded_columns(frame)
    result = coerce_types(result)
    result = normalize_text(result)

    result, missing_required = drop_missing_required(result)
    result, non_positive_price = drop_non_positive_price(result)
    result, price_above_ceiling = drop_price_above_ceiling(result)
    result, exact_duplicates = drop_exact_duplicates(result)
    result, duplicate_ids = drop_duplicate_ids(result)

    stats = CleanStats(
        rows_in=rows_in,
        missing_required=missing_required,
        non_positive_price=non_positive_price,
        price_above_ceiling=price_above_ceiling,
        exact_duplicates=exact_duplicates,
        duplicate_ids=duplicate_ids,
        missing_ids=count_missing_ids(result),
        rows_out=len(result),
    )
    return result.reset_index(drop=True), stats
