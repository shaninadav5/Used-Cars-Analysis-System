# Feature Specification: Used Cars End-to-End Analysis System

**Feature Branch**: `001-used-cars-system`

**Created**: 2026-08-20

**Status**: Specified (Phase 0 Compose shell verified; pipeline/analysis/insights not implemented)

**Input**: User description: "Build an end-to-end used-cars data analysis system: download the Craigslist vehicles dataset, load it into DuckDB without an external DB server, run five original analyses with SQL/numbers/graphs/explanations and an auto-generated Markdown report, and generate AI insights from a Streamlit button using OpenAI gpt-4o-mini. All three components run in Docker Compose. Development follows spec-kit SDD."

## Clarifications resolved (specify → plan)

These items were ambiguous in the assignment text and are now frozen so planning is not blocked.

| Topic | Decision |
| --- | --- |
| Dataset acquisition | Kaggle API when credentials exist; otherwise a manual zip/CSV placed under `data/raw/` |
| DuckDB location | File `data/processed/vehicles.duckdb` on a host bind mount shared by Compose services |
| Missing values | Drop rows missing `price`, `year`, or `manufacturer`. Analyses that need odometer or coordinates MUST exclude rows missing those fields rather than inventing values |
| Invalid prices | Remove every row with `price <= 0` |
| Duplicates | Drop exact duplicate rows; if `id` exists, keep the first occurrence per `id` |
| Insights payload | Send aggregated statistics JSON only — never raw 500k listings |
| Compose topology | Three services: `pipeline`, `analysis`, `app` |
| Tests | pytest unit tests only; OpenAI and Kaggle clients MUST be mocked |

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Load cleaned listings into DuckDB (Priority: P1)

An analyst obtains the Craigslist used-cars dataset (about 500,000 listings), runs the data pipeline in Docker, and ends with a validated DuckDB file. Cleaning includes missing-value handling, duplicate removal, type conversion, and removal of non-positive prices. After load, the pipeline prints validation results (row count and value ranges).

**Why this priority**: Nothing else can run without a trusted local table.

**Independent Test**: Run the `pipeline` Compose service against a tiny fixture CSV (unit tests) or the real dataset (manual). DuckDB exists and validation reports pass.

**Acceptance Scenarios**:

1. **Given** Kaggle credentials are configured, **When** the pipeline runs, **Then** it downloads the dataset (if not already present), cleans it, loads DuckDB, and prints a passing validation summary.
2. **Given** no Kaggle credentials but a CSV/zip exists in `data/raw/`, **When** the pipeline runs, **Then** it uses the local file and still produces a validated DuckDB file.
3. **Given** listings with `price <= 0`, duplicates, or wrong types, **When** cleaning runs, **Then** those rows are removed or converted according to the rules above.
4. **Given** load finished, **When** validation runs, **Then** it checks row count (> 0), `price` min > 0, and key columns have expected types.

---

### User Story 2 - Produce five original analyses and a Markdown report (Priority: P2)

An analyst runs the analysis component. It executes five original questions that do not appear on the Kaggle dataset page or in public notebooks. Each analysis includes a SQL query, a numerical result, a graph, and a short verbal explanation. A Markdown report is generated automatically and is visible in the Streamlit UI.

**Why this priority**: This is the core “original analysis” scoring area.

**Independent Test**: With a small in-memory DuckDB (unit) or the loaded file (manual), the report contains five sections each with SQL, a KPI, a chart path, and explanation text.

**Acceptance Scenarios**:

1. **Given** a loaded DuckDB file, **When** the `analysis` service runs, **Then** it writes `reports/original_analysis.md` plus five chart images.
2. **Given** the report, **When** a reviewer opens it, **Then** each of the five analyses has SQL, a numeric result, a graph, and a verbal explanation.
3. **Given** Kaggle page/notebook research, **When** the five questions are compared, **Then** none is a copy of the common public EDA (overall price histogram, top manufacturers, missingness table, simple year-vs-price, simple fuel bar chart as the whole analysis).

**Candidate analyses (must be re-checked against public notebooks before implementation):**

1. **Manufacturer mileage-price residual** — within model-year buckets, median price per 10,000 miles by manufacturer (efficiency after age, not a global scatter).
2. **Fuel premium by census region** — premium or discount of diesel/electric/hybrid vs gas *within the same US census region*.
3. **Transmission gap after controls** — automatic vs manual median price inside age × odometer buckets (not a raw transmission bar chart).
4. **Title–condition mismatch** — share of salvage/rebuilt titles listed as excellent or like-new, by manufacturer.
5. **Drivetrain climate gap** — 4WD/AWD vs 2WD/FWD price ratio in snow-belt states vs sun-belt states.

---

### User Story 3 - Generate AI insights from the UI (Priority: P3)

A user opens the Streamlit app, clicks **Generate Insights**, and sees at least three insights: a trend, an anomaly, and a correlation. Each insight is a bullet with a short explanation. If the API key is missing, the network fails, or the model returns invalid content, the UI shows a clear message instead of a stack trace.

**Why this priority**: Depends on aggregated stats from the loaded data, but is independently demonstrable with mocked stats.

**Independent Test**: Click the button with a key (manual) or unit-test the parser/error mapper with fixtures.

**Acceptance Scenarios**:

1. **Given** stats payload and a valid API key, **When** the user clicks Generate Insights, **Then** the UI shows ≥3 insights covering trend, anomaly, and correlation.
2. **Given** `OPENAI_API_KEY` is unset, **When** the user clicks the button, **Then** they see a message that the key is missing and how to set it.
3. **Given** a network/timeout failure, **When** the request fails, **Then** they see a network-error message, not a traceback.
4. **Given** a non-JSON or schema-invalid model reply, **When** parsing fails, **Then** they see an invalid-response message.

---

### Edge Cases

- Kaggle API fails or rate-limits: fall back to instructions for a manual `data/raw/` file; do not crash without a message.
- Raw file missing: pipeline exits non-zero with an actionable error.
- DuckDB missing when analysis or insights run: UI/service explains that the pipeline must run first.
- Extremely high prices or odometer outliers: keep them in the table unless `price <= 0`; analyses MAY winsorize or bucket for charts and MUST say so in the explanation.
- Empty OpenAI content or truncated JSON: treat as invalid response.
- Missing lat/long or state: geographic analyses skip those rows.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST acquire the Craigslist vehicles dataset via Kaggle API or a local file under `data/raw/`.
- **FR-002**: Pipeline MUST clean listings: handle missing values, drop duplicates, convert types, and remove `price <= 0`.
- **FR-003**: Pipeline MUST load cleaned listings into an in-process DuckDB file shared with other components.
- **FR-004**: Pipeline MUST validate after load (row count, price range, key dtypes) and report pass/fail.
- **FR-005**: Analysis component MUST run five original analyses, each with SQL, a numeric result, a graph, and a verbal explanation.
- **FR-006**: Analysis component MUST generate a Markdown report automatically.
- **FR-007**: Streamlit UI MUST present pipeline status, the analysis report and charts, and an AI insights section.
- **FR-008**: Generate Insights MUST send aggregated statistics to OpenAI `gpt-4o-mini` and render at least three insights (trend, anomaly, correlation) as bullets plus explanation.
- **FR-009**: Insights MUST show clear user messages for missing API key, network error, and invalid response.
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
- **SC-002**: After pipeline, DuckDB contains only `price > 0` rows and validation prints a row count greater than zero.
- **SC-003**: The Markdown report contains exactly five original analyses, each with SQL, a number, a graph, and an explanation.
- **SC-004**: Generate Insights returns at least one trend, one anomaly, and one correlation when the API succeeds.
- **SC-005**: Each of the three AI error cases shows a dedicated, non-technical user message.
- **SC-006**: `pytest` passes without network access and without the full dataset.
- **SC-007**: `spec-kit/` contains `constitution.md`, specs, and a change plan that match the running system.

## Assumptions

- Graders have Docker Desktop (or equivalent) on Windows or Linux.
- The candidate may use a Kaggle account; if API access is blocked, a manually downloaded zip is acceptable if documented.
- OpenAI API use may incur cost; the payload MUST stay small.
- Column names follow the public Craigslist vehicles dataset (`price`, `year`, `manufacturer`, `odometer`, `fuel`, `transmission`, `drive`, `title_status`, `condition`, `state`, `lat`, `long`, `posting_date`, `id`, etc.).
- Phase 0 delivers SDD artifacts plus a Compose shell only; US1–US3 behavior is implemented in later phases.
