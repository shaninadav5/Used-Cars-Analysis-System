# Tasks: Used Cars End-to-End Analysis System

**Input**: Design documents from `spec-kit/specs/001-used-cars-system/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/

**Tests**: Unit tests are required (assignment). No integration tests.

**Organization**: Tasks are grouped by user story. `[P]` = parallel-safe.

## Format: `[ID] [P?] [Story] Description`

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization and empty Compose shell (assignment Phase 0)

- [x] T001 Create repository layout (`src/`, `tests/unit/`, `docker/`, `spec-kit/`, `data/`, `reports/`, `screenshots/`)
- [x] T002 Initialize Git and spec-kit (`specify init --here --integration cursor-agent`)
- [x] T003 [P] Write constitution to `.specify/memory/constitution.md` and `spec-kit/constitution.md`
- [x] T004 [P] Write feature spec, plan, research, data-model, contracts, quickstart, change-plan
- [x] T005 Add `docker-compose.yml`, Dockerfiles, `requirements.txt`, `.env.example`, `.gitignore`
- [x] T006 Add Streamlit shell and pipeline/analysis stubs
- [x] T007 [P] Add README skeleton and `AI_USAGE_LOG.md`
- [x] T008 Wire pytest (`tests/unit/`) so the suite runs without the full dataset

**Checkpoint**: `docker compose up app` shows the Streamlit shell

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Shared paths, messages, and env handling used by all stories

- [x] T009 [P] Implement shared path helpers in `src/common/paths.py` (raw dir, duckdb path, reports dir)
- [x] T010 [P] Implement user-facing error message constants in `src/common/messages.py`
- [x] T011 Unit tests for path helpers and messages in `tests/unit/test_common.py`
- [x] T012 Document env vars in README (Kaggle + Gemini) without committing secrets

**Checkpoint**: Foundation ready — user stories can start

---

## Phase 3: User Story 1 - Load cleaned listings into DuckDB (Priority: P1) 🎯 MVP

**Goal**: Download/clean/load/validate Craigslist listings in the `pipeline` service

**Independent Test**: `docker compose run --rm pipeline` produces `data/processed/vehicles.duckdb` and prints validation

### Tests for User Story 1

- [x] T013 [P] [US1] Unit tests for price filter (`price <= 0` dropped, drop count reported) in `tests/unit/test_cleaning.py`
- [x] T014 [P] [US1] Unit tests for missing-value and duplicate rules, including keep-first per `id`, in `tests/unit/test_cleaning.py`
- [x] T015 [P] [US1] Unit tests for type conversion helpers, including unparseable values becoming null in `tests/unit/test_cleaning.py`
- [x] T016 [P] [US1] Unit tests for validation checks (row-count floor, price min, key nulls, dtypes) and pass/fail aggregation in `tests/unit/test_validation.py`
- [x] T016a [P] [US1] Unit tests for the acquisition decision: local file present, credentials only, API failure then local file, neither available, in `tests/unit/test_acquire.py`
- [x] T016b [P] [US1] Unit tests that the loader replaces (not appends) and excludes `description`, on a tiny in-memory DuckDB, in `tests/unit/test_load.py`
- [x] T016c [P] [US1] Unit test that the validation summary renderer includes every check and the acquisition source in `tests/unit/test_validation.py`

### Implementation for User Story 1

- [x] T017 [P] [US1] Implement acquisition fallback chain in `src/pipeline/acquire.py` (pure source resolver + Kaggle download wrapper + printed reason)
- [x] T018 [P] [US1] Implement cleaners in `src/pipeline/clean.py` as pure functions returning cleaned frame plus drop counts
- [x] T019 [US1] Implement chunked DuckDB load in `src/pipeline/load.py` (replace table, exclude `description`, dedupe across chunks)
- [x] T020 [US1] Implement validators in `src/pipeline/validate.py` against the thresholds in `data-model.md`
- [x] T020a [US1] Write the validation summary to `reports/pipeline_validation.md` and return a non-zero exit code on any failure (renderer, writer, and `exit_code` implemented; the CLI consumes them in T021)
- [x] T021 [US1] Wire CLI entry `src/pipeline/__main__.py` and Compose `pipeline` service (orchestration in `src/pipeline/runner.py`; exit codes 0 pass, 1 validation failed, 2 no dataset)
- [x] T022 [US1] Update README with Kaggle credentials, manual zip placement, and the pipeline run command
- [x] T022a [US1] Run the pipeline in Docker on the real dataset (426,880 read, 377,748 loaded, all checks passing, re-run reuses the local zip and rebuilds the table); validation UI evidence in `screenshots/step1.1.png` and `screenshots/step1.2.png`

**Checkpoint**: US1 is demonstrable independently

---

## Phase 4: User Story 2 - Original analyses and Markdown report (Priority: P2)

**Goal**: Five original analyses + auto report + charts in UI

**Independent Test**: Report has five sections with SQL, number, graph, explanation

### Tests for User Story 2

- [x] T023 [P] [US2] Unit tests for each analysis aggregator on tiny in-memory DuckDB in `tests/unit/test_analyses.py` (all five analyses covered)
- [x] T024 [P] [US2] Unit test that report renderer includes five required headings in `tests/unit/test_report.py`

### Implementation for User Story 2

- [x] T025 [US2] Re-check Kaggle page and public notebooks; replace any non-original candidate in spec.md (five questions frozen 2026-08-20; see research.md R5)
- [x] T026 [P] [US2] Implement analysis 1 SQL + chart in `src/analysis/` (`tipping_age.py`: From Depreciation to Appreciation — minimum-price trough)
- [x] T027 [P] [US2] Implement analysis 2 SQL + chart in `src/analysis/` (`price_per_mile.py`: dollars-per-mile by drivetrain in mileage buckets)
- [x] T028 [P] [US2] Implement analysis 3 SQL + chart in `src/analysis/` (`state_premium.py`: F-150 premium vs national cell median by state)
- [x] T029 [P] [US2] Implement analysis 4 SQL + chart in `src/analysis/` (`dealer_owner.py`: dealer tax from `/ctd/` vs `/cto/` at the same condition)
- [x] T030 [P] [US2] Implement analysis 5 SQL + chart in `src/analysis/` (`title_mismatch.py`: salvage/rebuilt/parts-only share among excellent/new/like-new listings)
- [x] T031 [US2] Implement Markdown report writer `src/analysis/report.py`
- [x] T032 [US2] Wire `analysis` Compose service and Streamlit report tab
- [x] T033 [US2] Capture screenshots of report and five charts

**Checkpoint**: US1 + US2 demonstrable

---

## Phase 5: User Story 3 - Generate AI insights (Priority: P3)

**Goal**: Button → stats payload → Gemini → ≥3 insights; three error cases

**Independent Test**: UI success path (manual) + mocked unit tests for errors/parser

### Tests for User Story 3

- [x] T034 [P] [US3] Unit tests for stats payload builder in `tests/unit/test_insights_payload.py`
- [x] T035 [P] [US3] Unit tests for JSON parser (valid, truncated, missing keys) in `tests/unit/test_insights_parse.py`
- [x] T036 [P] [US3] Unit tests mapping missing key / network / invalid response to user messages in `tests/unit/test_insights_errors.py`

### Implementation for User Story 3

- [x] T037 [US3] Implement payload builder `src/insights/payload.py`
- [x] T038 [US3] Implement Gemini client wrapper with timeout `src/insights/client.py`
- [x] T039 [US3] Implement parser and error mapping `src/insights/parse.py`
- [x] T040 [US3] Wire Streamlit Generate Insights button and readable bullet rendering
- [x] T041 [US3] Capture screenshots of success and each error state
- [x] T042 [US3] Update README with `.env` Gemini setup

**Checkpoint**: All three user stories independently demonstrable

---

## Phase 6: Polish & Cross-Cutting Concerns

- [x] T043 [P] Finish README (architecture, SDD pointer, run order, tests, screenshots)
- [x] T044 [P] Audit `AI_USAGE_LOG.md` for every AI session
- [x] T045 Confirm `docker-compose.yml` is the supported run path; pin image/deps
- [x] T046 Run `/speckit-analyze` mentally against spec/plan/tasks; fix drift in change-plan
- [x] T047 Collect presentation screenshots under `screenshots/`
- [x] T048 [US3] Map Gemini HTTP 400 / 403 / 404 to dedicated user messages in `src/insights/client.py`

---

## Dependencies & Execution Order

- Setup (Phase 1) is this assignment Phase 0 — complete (Compose shell verified)
- Foundational (Phase 2) blocks US1–US3
- US1 (P1) before US2/US3 for the real dataset path; payload/parser can be unit-tested with fixtures in parallel
- Polish after US3

## Implementation Strategy

1. Complete Setup (this slice)
2. Foundational helpers + unit tests
3. US1 pipeline
4. US2 analyses (after Kaggle originality check)
5. US3 insights
6. Docs, screenshots, spec converge
