# Research: Used Cars End-to-End Analysis System

**Date**: 2026-08-20  
**Feature**: `001-used-cars-system`

## R1. Where graders will look for SDD

**Decision:** Keep authentic spec-kit under `.specify/` and Cursor skills under `.cursor/skills/`. Put the assignment-facing pack in `spec-kit/` (`constitution.md`, `change-plan.md`, `specs/`). Point `.specify/feature.json` at `spec-kit/specs/001-used-cars-system`.

**Why:** The rubric asks for a `/spec-kit` folder. GitHub spec-kit uses `.specify/` and `specs/`. Dual layout satisfies both without pretending the CLI was unused.

**Rejected:** Root-only `specs/` (graders might miss it). `spec-kit/` without `.specify/` (SDD would look handwritten and fake).

## R2. Compose topology

**Decision:** Three services — `pipeline` (batch), `analysis` (batch), `app` (Streamlit) — on one Compose network `used-cars`. Shared host bind mounts `./data` and `./reports` (one workspace, two frozen paths) so a Windows grader can open DuckDB and Markdown on disk. No `depends_on`: pipeline and analysis exit when done; attaching them to `app` would re-run the ~1.5 GB load on every `docker compose up`. Run order is documented: pipeline → analysis → app.

**Why:** Maps 1:1 to the three scored components. Bind mounts beat a named volume on Docker Desktop for Windows because files stay in the repo.

**Rejected:** One container with three scripts (weaker Docker score). A DuckDB server container (violates constitution). `depends_on: service_completed_successfully` from `app` (would reload the warehouse every UI start).

## R3. Dataset acquisition

**Decision:** A fallback chain rather than a single mode. Reuse an existing `data/raw/` file first; otherwise try the Kaggle API (`KAGGLE_API_TOKEN`, or the legacy `KAGGLE_USERNAME` / `KAGGLE_KEY` pair); if the API attempt fails, re-check `data/raw/`; otherwise exit non-zero with instructions. Never commit the dataset.

**Why:** Assignment allows API or manual, and graders may lack Kaggle. Checking the local file first avoids re-downloading ~1.5 GB on every run, which "API first" would do. Behavior for a grader without credentials is identical either way.

**Rejected:** API-first (wasteful re-download). Manual-only (forces a setup step that the API can do). Silent fallback (the run must say which source it used, or a stale local file could be mistaken for a fresh download).

**Testing note:** The choice is a pure function over two facts — does a usable raw file exist, are credentials present — returning source plus reason. All four branches are unit-testable with no network.

## R7. Loading a ~1.5 GB CSV inside a container

**Decision:** Read in bounded chunks with pandas and apply the same pure cleaning functions per chunk, appending into DuckDB; drop `description` at read time; replace the table at the start of each run.

**Why:** One DataFrame of the full file can exceed the memory Docker Desktop grants a container. Chunking keeps peak memory flat while preserving pure, unit-testable cleaners.

**Rejected:** Loading the CSV entirely inside DuckDB SQL (`read_csv_auto`) — fast, but the cleaning rules would live in SQL instead of the tested Python functions, creating two sources of truth. Loading everything into one DataFrame (memory risk). Appending without replace (silent double-loads).

## R4. Insights payload

**Decision:** Build a compact JSON of group-by aggregates (medians, counts, top mismatches). Cap list lengths at 15. Do not send raw listings.

After the five analyses were frozen (R5), the payload keys were aligned with those analyses (collector troughs, high-mileage $/mi by drivetrain, F-150 state premium, dealer–owner gap, title–condition mismatch) plus a dataset summary and the five KPI headlines. Earlier candidate groups (fuel-by-region, climate-band drivetrain, transmission gap) are **not** sent.

The Gemini call uses `gemini-3.6-flash` with a 30-second timeout and **no SDK retries**. Missing key, network/timeout, invalid JSON/schema, HTTP 429 / resource-exhausted quota, HTTP 400 INVALID_ARGUMENT, HTTP 403 PERMISSION_DENIED, and HTTP 404 NOT_FOUND each map to a named user message. Other API status errors map to a generic API-error message. Tests mock the client; pytest never calls the API. The last successful parsed insights MAY be cached under `reports/last_insights.json` (no API key) so a demo can show bullets without a second paid call. The original assignment named OpenAI `gpt-4o-mini`; the implementation was switched to Gemini after the OpenAI project ran out of credit. `gemini-2.0-flash` was retired (404); the live model is `gemini-3.6-flash`.

**Why:** 500k rows cannot fit a prompt; cost and latency would explode. Insights should comment on the same evidence the report already showed.

## R5. Original analyses

**Decision:** Freeze these five questions (2026-08-20). They replace the earlier candidates.

1. From Depreciation to Appreciation: Minimum-Price Trough Analysis for Older Vehicles (trough year of median price vs year, by manufacturer).
2. Price-per-mile by drivetrain inside mileage buckets.
3. State residual premium for Ford F-150 after year × mileage buckets.
4. Dealer vs owner median gap from `/cto/` vs `/ctd/` in the URL, missing condition kept.
5. Title–condition mismatch (salvage/rebuilt/parts-only listed as excellent/new/like-new).

**Originality check:** The Kaggle dataset page and typical notebooks (price vs year including vintage spikes, odometer vs price, manufacturer counts, 4WD costs more, raw state price maps, cylinder-price correlation) were reviewed before this freeze. A global U-curve, a raw geographic map, and “cylinders in sports cars” were rejected as too close to public EDA. Dealer-vs-owner from the URL path and title–condition mismatch were not the main question in those notebooks.

**Analysis 1 rules:** require a minimum listing count per manufacturer-year and a minimum number of years per manufacturer. A trough is a collector U-turn only if both arms exist (an older year and a newer year have higher medians) and the trough age is at least 15 years. That rejects cheap 2021 listing clusters that otherwise look like a “minimum”. Production thresholds: 25 listings per cell, 10 years of data, 15-year minimum age.

**Why:** Originality is scored. Each analysis still has SQL, one KPI, one chart, and a 3–6 sentence explanation.

## R6. Testing

**Decision:** pytest on tiny pandas/DuckDB fixtures and mocked HTTP. A Compose `test` profile is optional later; Phase 0 wires `tests/unit/` only.

**Why:** Unit tests only.
