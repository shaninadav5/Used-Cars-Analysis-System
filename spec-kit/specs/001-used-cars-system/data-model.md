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
| price | DOUBLE | MUST be > 0 after clean |
| year | INTEGER | Drop row if missing |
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
| description | VARCHAR | Not sent to the AI model |
| county | VARCHAR | Often empty in this dataset |
| state | VARCHAR | Two-letter code when present |
| lat | DOUBLE | Geo analyses drop nulls |
| long | DOUBLE | Geo analyses drop nulls |
| posting_date | TIMESTAMP | Parsed from source string |

**Cleaning rules**

- Drop `price <= 0`.
- Drop missing `price`, `year`, `manufacturer`.
- Drop exact duplicate rows; if `id` is present, keep first per `id`.
- Coerce numeric/date columns; unparseable values become null and then follow the missingness rules above.

## Derived / ephemeral entities

### analysis_result (files, not a table)

Per analysis: SQL string, scalar KPI (and optional small result table), chart PNG path, explanation paragraph. Five instances.

### original_analysis.md

Markdown report written to `reports/original_analysis.md`.

### stats_payload

JSON document described in `contracts/stats-payload.md`. Built from `listings` aggregates at insights time.

### insight

`type` ∈ {trend, anomaly, correlation}, `title`, `explanation`. At least one of each type per successful Generate Insights call.

## Storage layout

```text
data/raw/          # zip/csv — gitignored
data/processed/vehicles.duckdb
reports/           # markdown + png — gitignored except .gitkeep
screenshots/       # committed evidence for graders
```
