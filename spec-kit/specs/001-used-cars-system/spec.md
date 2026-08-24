# Feature Specification: Used Cars End-to-End Analysis System

**Feature Branch**: `001-used-cars-system`

**Created**: 2026-08-20

**Status**: Specified (pipeline, five original analyses, Generate Insights, Docker polish, and Phase 5 evidence complete)

**Input**: User description: "Build an end-to-end used-cars data analysis system: download the Craigslist vehicles dataset, load it into DuckDB without an external DB server, run five original analyses with SQL/numbers/graphs/explanations and an auto-generated Markdown report, and generate AI insights from a Streamlit button using OpenAI gpt-4o-mini. All three components run in Docker Compose. Development follows spec-kit SDD."

The original brief named OpenAI `gpt-4o-mini`. Generate Insights now uses Gemini `gemini-3.6-flash` (FR-008).

## Clarifications resolved (specify → plan)

These items were ambiguous in the assignment text and are now frozen so planning is not blocked.

| Topic | Decision |
| --- | --- |
| Dataset acquisition | Fallback chain, in order: (1) reuse a usable CSV/zip already under `data/raw/`; (2) download via Kaggle API when `KAGGLE_API_TOKEN` is set, or the legacy `KAGGLE_USERNAME` and `KAGGLE_KEY` pair; (3) if the API attempt fails for any reason, re-check `data/raw/`; (4) otherwise exit non-zero naming the directory to fill and the variable to set |
| Local file precedence | An existing raw file is reused without a network call. The pipeline MUST NOT re-download a multi-gigabyte file on every run |
| Acquisition transparency | The pipeline MUST print which source it used (local file or Kaggle API) and, on fallback, why the API attempt failed |
| DuckDB location | File `data/processed/vehicles.duckdb` on a host bind mount shared by Compose services |
| Load strategy | Read the source CSV in bounded chunks and apply the same pure cleaning functions to each chunk, so container memory stays bounded on a ~1.5 GB file |
| Excluded column | `description` is not loaded; it is the largest field and no analysis or insight uses it |
| Re-run behavior | The `listings` table is replaced on every run, so repeated runs cannot double-load |
| Missing values | Drop rows missing `price`, `year`, or `manufacturer`. Analyses that need odometer or coordinates MUST exclude rows missing those fields rather than inventing values |
| Invalid prices | Remove every row with `price <= 0` |
| Implausible prices | Remove every row with `price > 1,000,000`. Listings in the hundreds of millions are typos or phone numbers, not cars, and they distort charts. The ceiling is a named constant, the drop count is reported separately from the `price <= 0` count, and the threshold was re-verified against the real price distribution during the first full run. The user then reviewed the 48 dropped listings one by one to reinforce keeping the rule; none was a plausible asking price |
| Duplicate strategy | Exact-match only. No fuzzy matching on vehicle attributes: several genuine dealer listings can share model, year, price, and region, and deleting them would bias the geographic analyses |
| Rows without an `id` | Counted and reported, never deleted on suspicion. `id` is expected to be populated for every row; the validation report proves it rather than assuming it |
| Model year validity | `year` MUST be a whole number between 1900 and the next calendar year. A fractional or out-of-range value is treated as missing — and therefore drops the row — instead of being rounded into a plausible year the source never stated |
| Duplicates | Drop exact duplicate rows; among rows with a valid `id`, keep the first occurrence per `id` |
| Validation thresholds | Row count ≥ 300,000 after cleaning; `price` minimum > 0; zero nulls in `price`, `year`, `manufacturer`; expected dtypes on those columns |
| Validation outcome | A pass prints the summary and exits 0. Any failed check prints the failure and exits non-zero, so a broken load cannot look successful |
| Validation evidence | The same summary is written to `reports/pipeline_validation.md`, including how many rows each cleaning rule dropped |
| Insights payload | Aggregates from the five frozen analyses plus a dataset summary — never raw listings; lists capped at 15; `gemini-3.6-flash` with a 30s timeout |
| Compose topology | Three services: `pipeline`, `analysis`, `app` |
| Tests | pytest unit tests only; Gemini and Kaggle clients MUST be mocked |

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Load cleaned listings into DuckDB (Priority: P1)

An analyst obtains the Craigslist used-cars dataset (about 500,000 listings), runs the data pipeline in Docker, and ends with a validated DuckDB file. Cleaning includes missing-value handling, duplicate removal, type conversion, and removal of non-positive prices. After load, the pipeline prints validation results (row count and value ranges) and writes the same summary to `reports/`.

**Why this priority**: Nothing else can run without a trusted local table.

**Independent Test**: Run the `pipeline` Compose service against a tiny fixture CSV (unit tests) or the real dataset (manual). DuckDB exists and validation reports pass.

**Acceptance Scenarios**:

1. **Given** Kaggle credentials are configured and `data/raw/` is empty, **When** the pipeline runs, **Then** it downloads the dataset, cleans it, loads DuckDB, and prints a passing validation summary.
2. **Given** no Kaggle credentials but a CSV/zip exists in `data/raw/`, **When** the pipeline runs, **Then** it uses the local file and still produces a validated DuckDB file.
3. **Given** a usable raw file already exists, **When** the pipeline runs again, **Then** it reuses that file instead of downloading, and states which source it used.
4. **Given** credentials are set but the Kaggle API call fails (bad key, 403, timeout), **When** acquisition runs, **Then** the failure reason is printed and `data/raw/` is re-checked before giving up.
5. **Given** neither a raw file nor working credentials, **When** the pipeline runs, **Then** it exits non-zero with a message naming `data/raw/` and the two environment variables.
6. **Given** listings with `price <= 0`, duplicates, or wrong types, **When** cleaning runs, **Then** those rows are removed or converted according to the rules above, and the number of rows dropped by each rule is reported.
7. **Given** the source file is about 1.5 GB, **When** the pipeline loads it, **Then** it processes bounded chunks rather than holding the whole file in memory.
8. **Given** the pipeline has already run once, **When** it runs a second time, **Then** the `listings` table is replaced and the row count does not double.
9. **Given** load finished, **When** validation runs, **Then** it checks row count (≥ 300,000), `price` min > 0, no nulls in `price`/`year`/`manufacturer`, and expected dtypes, printing pass and exiting 0.
10. **Given** any validation check fails, **When** validation finishes, **Then** the failing check is named and the process exits non-zero.
11. **Given** a listing whose `year` is fractional (`2014.7`), absurd (`3000`), or too large for a 64-bit integer, **When** cleaning runs, **Then** the year is treated as missing and the row is dropped, and the run does not crash.
12. **Given** listings priced above $1,000,000, **When** cleaning runs, **Then** they are dropped and counted separately from non-positive prices, and a price of exactly $1,000,000 is kept.
13. **Given** several genuine listings that share manufacturer, model, year, price, and region, **When** deduplication runs, **Then** all of them survive, because only exact full-row matches and repeated `id` values are removed.
14. **Given** rows whose `id` is missing, **When** the pipeline finishes, **Then** the validation report states how many such rows exist and none of them were dropped for lacking an `id`.

---

### User Story 2 - Produce five original analyses and a Markdown report (Priority: P2)

An analyst runs the analysis component. It executes five original questions that do not appear on the Kaggle dataset page or in public notebooks. Each analysis includes a SQL query, a numerical result, a graph, and a short verbal explanation. A Markdown report is generated automatically and is visible in the Streamlit UI.

**Why this priority**: This is the core “original analysis” scoring area.

**Independent Test**: With a small in-memory DuckDB (unit) or the loaded file (manual), the report contains five sections each with SQL, a KPI, a chart path, and explanation text.

**Acceptance Scenarios**:

1. **Given** a loaded DuckDB file, **When** the `analysis` service runs, **Then** it writes `reports/original_analysis.md` plus five chart images.
2. **Given** the report, **When** a reviewer opens it, **Then** each of the five analyses has SQL, a numeric result, a graph, and a verbal explanation.
3. **Given** Kaggle page/notebook research, **When** the five questions are compared, **Then** none is a copy of the common public EDA (overall price histogram, top manufacturers, missingness table, simple year-vs-price, simple fuel bar chart as the whole analysis).

**Candidate analyses (frozen 2026-08-20 after a Kaggle page/notebook check; T025):**

Public notebooks already do overall price histograms, top manufacturers, missingness, raw price-vs-year (including a vintage spike), raw odometer-vs-price, “4WD costs more”, and raw price-by-state. None of the five below is that chart as the whole analysis.

1. **From Depreciation to Appreciation: Minimum-Price Trough Analysis for Older Vehicles** — for which manufacturers do older cars start getting more expensive, and in which manufacturing year does that begin? Median price by manufacturer × year (minimum listing count per cell and per brand). The KPI is that trough year: the cheapest year on the curve after which older cars cost more (depreciation turns into appreciation). A brand counts only if it is a real U: at least one older year *and* one newer year are more expensive, and those cars are at least 15 years old. Cheap clusters in the newest listing year are not collectors. Not a global price-vs-year scatter.
2. **Price-per-Mile by Drivetrain** — is dollars-per-mile (`price / odometer`) different for 4WD vs FWD across mileage buckets? Drop null, non-positive, and odometer above 500,000. Map `awd` into 4WD; the source values are `4wd` / `fwd` / `rwd`. Buckets: 0–50k, 50–100k, 100–150k, 150k+. KPI: median dollars-per-mile in the 150k+ bracket, plus the 4WD vs FWD percent gap. Chart: grouped box plot (bucket × drivetrain). Not a raw “4WD costs more” bar.
3. **State Model Premium** — how does Ford F-150 price vary by state after holding year and mileage fixed? Match `f-150` / `f150` / `f 150`. Each listing is compared to the national median in the same year band and mileage band; the state KPI is the median of those gaps. SQL only; no regression. Minimum 30 listings per state. KPI: largest premium and deepest discount. Chart: horizontal bars of the ten highest and ten lowest states. Not a raw choropleth of average pickup prices.
4. **Dealer vs. Owner Price Gap** — how large is the price gap between dealers and private owners at the same declared condition? Seller type from the URL (`/ctd/` dealer, `/cto/` owner). Missing `condition` is kept as its own group. KPI: average percent “dealer tax” across condition levels that have both sides (minimum 50 listings per cell). Chart: grouped bars of median price by condition and seller. Not a raw dealer-vs-owner average that ignores condition. The written explanation records that the tax is not uniform: well-defined labels (like new, fair) sit near 30%, while vague labels (good, missing) mix different inventory and inflate the gap.
5. **Title-Condition Mismatch Analysis** — what share of excellent, new, or like-new listings carry a salvage, rebuilt, or parts-only title? KPI: mismatch count / premium-condition listings. Chart: heatmap of title_status × condition counts, not a salvage-price scatter. Manufacturer rates are reported for brands with at least 50 premium listings.

---

### User Story 3 - Generate AI insights from the UI (Priority: P3)

A user opens the Streamlit app, clicks **Generate Insights**, and sees at least three insights: a trend, an anomaly, and a correlation. Each insight is a bullet with a short explanation. If the API key is missing, the network fails, or the model returns invalid content, the UI shows a clear message instead of a stack trace.

**Why this priority**: Depends on aggregated stats from the loaded data, but is independently demonstrable with mocked stats.

**Independent Test**: Click the button with a key (manual) or unit-test the parser/error mapper with fixtures.

**Acceptance Scenarios**:

1. **Given** stats payload and a valid API key, **When** the user clicks Generate Insights, **Then** the UI shows ≥3 insights covering trend, anomaly, and correlation.
2. **Given** `GEMINI_API_KEY` is unset, **When** the user clicks the button, **Then** they see a message that the key is missing and how to set it.
3. **Given** a network/timeout failure, **When** the request fails, **Then** they see a network-error message, not a traceback.
4. **Given** a non-JSON or schema-invalid model reply, **When** parsing fails, **Then** they see an invalid-response message.
6. **Given** Gemini returns HTTP 400 INVALID_ARGUMENT (and it is not an invalid API key), **When** the request fails, **Then** they see an invalid-argument message, not a traceback.
7. **Given** Gemini returns HTTP 403 PERMISSION_DENIED, **When** the request fails, **Then** they see a permission-denied message, not a traceback.
8. **Given** Gemini returns HTTP 404 NOT_FOUND (retired or unknown model), **When** the request fails, **Then** they see a model-not-found message, not a traceback.

---

### Edge Cases

- Kaggle API fails, rate-limits, returns 401/403, or times out: print the reason, re-check `data/raw/`, and only then exit with manual instructions. Never surface a raw traceback.
- Raw file missing: pipeline exits non-zero with an actionable error.
- Raw directory holds a partial or corrupt download: treat it as unusable, report it, and fall through the chain rather than loading a truncated file.
- Container memory is limited: chunked reading keeps peak memory bounded regardless of source file size.
- DuckDB missing when analysis or insights run: UI/service explains that the pipeline must run first.
- Extremely high prices or odometer outliers: keep them in the table unless `price <= 0`; analyses MAY winsorize or bucket for charts and MUST say so in the explanation.
- Empty Gemini content or truncated JSON: treat as invalid response.
- Gemini HTTP 429 / resource exhausted: show a quota/billing message, never a traceback.
- Gemini HTTP 400 INVALID_ARGUMENT (except invalid API key): show an invalid-argument message, never a traceback.
- Gemini HTTP 403 PERMISSION_DENIED: show a permission-denied message, never a traceback.
- Gemini HTTP 404 NOT_FOUND: show a model-not-found message, never a traceback.
- Other Gemini HTTP errors (401 mapped as missing/invalid key; 5xx): show a clear API-error or missing-key message, never a traceback.
- Missing lat/long or state: geographic analyses skip those rows.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST acquire the dataset by the documented fallback chain: reuse `data/raw/`, else Kaggle API, else re-check `data/raw/`, else exit non-zero with actionable instructions.
- **FR-001a**: System MUST report which acquisition source it used, and the reason when it falls back.
- **FR-002**: Pipeline MUST clean listings: handle missing values, drop duplicates, convert types, and remove `price <= 0`.
- **FR-002a**: Cleaning MUST be implemented as pure functions applied per chunk, so unit tests can exercise every rule on small DataFrames.
- **FR-002b**: Pipeline MUST report how many rows each cleaning rule removed.
- **FR-002c**: Pipeline MUST drop prices above a documented ceiling and count them separately from non-positive prices.
- **FR-002d**: Pipeline MUST NOT deduplicate on vehicle attributes, and MUST report the number of rows lacking an `id` instead of removing them.
- **FR-003**: Pipeline MUST load cleaned listings into an in-process DuckDB file shared with other components, excluding `description`, and MUST replace the table so re-runs do not duplicate rows.
- **FR-004**: Pipeline MUST validate after load (row count ≥ 300,000, `price` min > 0, no nulls in key columns, expected dtypes) and report pass/fail.
- **FR-004a**: Pipeline MUST exit non-zero when any validation check fails.
- **FR-004b**: Pipeline MUST write the validation summary to `reports/pipeline_validation.md` in addition to stdout.
- **FR-005**: Analysis component MUST run five original analyses, each with SQL, a numeric result, a graph, and a verbal explanation.
- **FR-006**: Analysis component MUST generate a Markdown report automatically.
- **FR-007**: Streamlit UI MUST present pipeline status, the analysis report and charts, and an AI insights section.
- **FR-008**: Generate Insights MUST send aggregated statistics to Gemini `gemini-3.6-flash` and render at least three insights (trend, anomaly, correlation) as bullets plus explanation.
- **FR-009**: Insights MUST show clear user messages for missing API key, network error, and invalid response.
- **FR-009a**: Insights MUST show a clear quota/billing message for Gemini rate-limit or resource-exhausted errors, and MUST NOT surface a traceback.
- **FR-009b**: Insights MUST show dedicated user messages for Gemini HTTP 400 INVALID_ARGUMENT, 403 PERMISSION_DENIED, and 404 NOT_FOUND, and MUST NOT surface a traceback.
- **FR-010**: All three components MUST run via `docker-compose.yml`.
- **FR-011**: Automated tests MUST be pytest unit tests only.
- **FR-012**: Secrets and the raw ~500k-row dataset MUST NOT be stored in Git.

### Key Entities

- **Listing**: One Craigslist vehicle ad (price, year, manufacturer, odometer, fuel, transmission, drive, title_status, condition, state, region, coordinates, posting date, and related attributes).
- **Cleaned warehouse**: DuckDB table of listings after cleaning and type conversion.
- **Analysis result**: SQL text, numeric KPI, chart file, and explanation for one original question.
- **Analysis report**: Markdown document assembling all five analysis results.
- **Stats payload**: Compact JSON aggregates sent to the model (counts, medians, group-by summaries).
- **Insight**: Model output item with type (trend / anomaly / correlation), title, and explanation.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A grader can follow `README.md` and bring the system up with Docker Compose alone.
- **SC-002**: After pipeline, DuckDB contains only `price > 0` rows, validation prints a row count of at least 300,000, exits 0, and leaves a `reports/pipeline_validation.md` summary.
- **SC-003**: The Markdown report contains exactly five original analyses, each with SQL, a number, a graph, and an explanation.
- **SC-004**: Generate Insights returns at least one trend, one anomaly, and one correlation when the API succeeds.
- **SC-005**: Each of the three AI error cases shows a dedicated, non-technical user message.
- **SC-006**: `pytest` passes without network access and without the full dataset.
- **SC-007**: `spec-kit/` contains `constitution.md`, specs, and a change plan that match the running system.

## Assumptions

- Graders have Docker Desktop (or equivalent) on Windows or Linux.
- The candidate may use a Kaggle account; if API access is blocked, a manually downloaded zip is acceptable if documented.
- Gemini API use may incur cost or hit a free-tier limit; the payload MUST stay small.
- Column names follow the public Craigslist vehicles dataset (`price`, `year`, `manufacturer`, `odometer`, `fuel`, `transmission`, `drive`, `title_status`, `condition`, `state`, `lat`, `long`, `posting_date`, `id`, etc.).
- Phase 0 delivered SDD artifacts plus a Compose shell only; US1–US3 and the Phase 5 evidence pack are now implemented.
- Published versions of this dataset differ in row count (roughly 426k–500k). The 300,000-row validation threshold is a sanity floor after cleaning, not an exact expected count.
