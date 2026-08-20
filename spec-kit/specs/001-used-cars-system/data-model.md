# Data Model: Used Cars End-to-End Analysis System

**Date**: 2026-08-20  
**Feature**: `001-used-cars-system`

## listings (DuckDB table)

Primary warehouse after cleaning. Exact source columns follow the Craigslist vehicles dataset; types below are the *loaded* types.

| Column | Type | Notes |
| --- | --- | --- |
| id | BIGINT | Unique listing id when present |
| url | VARCHAR | Source listing URL |
| region | VARCHAR | Craigslist region slug/name |
| region_url | VARCHAR | |
| price | DOUBLE | MUST be > 0 and <= 1,000,000 after clean |
| year | INTEGER | Drop row if missing, fractional, or outside 1900..next calendar year |
| manufacturer | VARCHAR | Drop row if missing |
| model | VARCHAR | |
| condition | VARCHAR | |
| cylinders | VARCHAR | Keep as text; dataset is mixed |
| fuel | VARCHAR | |
| odometer | DOUBLE | May be null; mileage analyses drop nulls |
| title_status | VARCHAR | |
| transmission | VARCHAR | |
| VIN | VARCHAR | |
| drive | VARCHAR | 4wd / fwd / rwd / etc. |
| size | VARCHAR | |
| type | VARCHAR | body type |
| paint_color | VARCHAR | |
| image_url | VARCHAR | |
| county | VARCHAR | Often empty in this dataset |
| state | VARCHAR | Two-letter code when present |
| lat | DOUBLE | Geo analyses drop nulls |
| long | DOUBLE | Geo analyses drop nulls |
| posting_date | TIMESTAMP | Parsed from source string |

`description` is present in the source CSV but is **not** loaded. It is the largest field, no analysis or insight consumes it, and excluding it materially reduces memory and file size.

**Cleaning rules**

- Drop `price <= 0`.
- Drop `price > 1_000_000` (`MAX_PRICE`). Counted separately from non-positive prices. A price of exactly the ceiling is kept.
- Drop missing `price`, `year`, `manufacturer`.
- Drop exact duplicate rows (identical in every column).
- Among rows with a non-null `id`, keep the first per `id`. Rows without an `id` are never treated as duplicates of one another; their count is reported instead.
- Never deduplicate on vehicle attributes. Multiple genuine dealer listings can share manufacturer, model, year, price, and region.
- Coerce numeric/date columns; unparseable values become null and then follow the missingness rules above.
- Treat a `year` that is fractional or outside 1900..next calendar year as unparseable. Rounding it would invent a model year the listing never stated, and an out-of-range value would overflow a 64-bit integer cast and abort the run.

Each rule is a pure function over a DataFrame so it can be unit-tested on a handful of rows, and each reports how many rows it removed.

**Load rules**

- The source CSV is read in bounded chunks; the same cleaning functions run per chunk.
- `listings` is created fresh on every run (replace, not append), so re-running the pipeline cannot double-load.
- Duplicate removal applies within the accumulated table, not only within a chunk.

## Validation contract

Checks run after load and are reported together:

| Check | Rule | Failure meaning |
| --- | --- | --- |
| Row count | `>= 300,000` | Load truncated, or cleaning dropped far too much |
| Price floor | `min(price) > 0` | The `price <= 0` rule did not apply |
| Price ceiling | `max(price) <= 1,000,000` | The implausible-price rule did not apply |
| Key nulls | zero nulls in `price`, `year`, `manufacturer` | Missing-value rule did not apply |
| Types | `price`/`odometer` numeric, `year` integer, `posting_date` timestamp | Type conversion failed |

All checks pass → print summary, exit 0. Any check fails → name the failing check, exit non-zero.

### pipeline_validation.md

Written to `reports/pipeline_validation.md` on every run: acquisition source used, rows read, rows dropped per cleaning rule (including implausible prices as their own line), rows lacking an `id`, final row count, price range, and each check with pass/fail. This is the evidence artifact for the pipeline component.

The price ceiling was re-verified against the real dataset on 2026-08-20 and is **kept at 1,000,000**. Of 426,880 source rows, 53 carried a price above the ceiling and every one is data entry garbage rather than a collector car: the smallest are the repeated-digit and keypad-sequence values 1,111,111 and 1,234,567, and the largest run into the billions (3,736,928,711), which are phone numbers or overflowed integers. Seven listings sit at exactly 1,000,000 and are kept, per the inclusive rule.

The 48 rows attributed to this rule (the other 5 had already been dropped for a missing manufacturer) were listed vehicle-by-vehicle and reviewed by the user specifically to reinforce the decision to keep the rule. Inspection confirmed none looked like a genuine asking price, so the ceiling stands.

The pipeline reported 48 of those 53, because rules apply in order and 5 of the rows were already dropped for a missing `year` or `manufacturer`. Per-rule counts in the report are therefore drops attributable to each rule in sequence, not counts of every source row matching each condition; the report states this.

Rows without an `id` were also confirmed at **zero**, settling the deduplication concern with evidence instead of an assumption.

## Derived / ephemeral entities

### analysis_result (files, not a table)

Per analysis: SQL string, scalar KPI (and optional small result table), chart PNG path, explanation paragraph. Five instances.

### original_analysis.md

Markdown report written to `reports/original_analysis.md`.

### stats_payload

JSON document described in `contracts/stats-payload.md`. Built at insights time from `listings` dataset totals plus the five frozen-analysis aggregates (not raw rows).

### insight

`type` ∈ {trend, anomaly, correlation}, `title`, `explanation`. At least one of each type per successful Generate Insights call.

## Storage layout

```text
data/raw/          # zip/csv — gitignored, reused across runs
data/processed/vehicles.duckdb
reports/           # markdown + png — gitignored except .gitkeep
  pipeline_validation.md
  original_analysis.md
screenshots/       # committed evidence for graders
```
