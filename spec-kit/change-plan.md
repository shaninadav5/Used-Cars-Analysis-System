# Change Plan: Used Cars Analysis System

**Date**: 2026-08-20  
**Constitution**: v1.0.0  
**Active feature**: `spec-kit/specs/001-used-cars-system`

This is the assignment-facing change plan (spec-kit). It translates `tasks.md` into delivery slices that match the rubric.

## Slice A — Phase 0 (complete)

**Intent:** Prove SDD and a runnable Docker shell before any pipeline logic.

**Includes:** Git repo, `specify init`, constitution, spec, plan, research, data-model, contracts, tasks, this change plan, Compose skeleton, Streamlit placeholder, README + AI usage log skeletons, pytest wiring.

**Does not include:** Kaggle download, DuckDB load, real analyses, live OpenAI calls.

**Exit:** `docker compose up app` shows the three-section UI; `pipeline` and `analysis` stubs exit 0. **Met 2026-08-20:** images built; stubs exit 0; `pytest` 3 passed in the `app` image; Streamlit HTTP 200 on port 8501.

## Slice B — Foundational + Component 1 (pipeline) (complete)

T009–T022a. Scoring: Downloading data and loading (15).

**Sequenced as seven approved steps:** (1) spec update — acquisition fallback chain and hardening rules, no code; (2) foundational path/message helpers plus tests; (3) pure cleaners plus tests; (4) acquisition resolver plus mocked tests; (5) chunked DuckDB load; (6) validation with non-zero exit and `reports/pipeline_validation.md`; (7) real dataset run in Docker, screenshot, README and AI log.

**Exit:** `docker compose run --rm pipeline` writes `data/processed/vehicles.duckdb`, prints a passing validation summary, exits 0, and leaves the validation report.

## Slice C — Component 2 (original analysis) (complete)

T023–T033. Scoring: Original analysis and insights (20). Five questions frozen after the notebook check (research.md R5). Implementation is one analysis at a time, starting with the minimum-price trough for older vehicles. T024 report-renderer test and T033 report/chart screenshots collected 2026-08-23.

## Slice D — Component 3 (AI insights) (complete)

T034–T042. Scoring: Generating AI insights (15). Payload contract aligned with the five frozen analyses (not the pre-T025 candidate groups). Model `gemini-3.6-flash`, 30s timeout, mocked unit tests only.

## Slice E — Hardening deliverables (complete)

T043–T047. Scoring: Docker polish (15), testing (10), documentation (5), AI usage log (5). Re-check SDD pack (15). T043/T045: Compose-only path, `used-cars` network, shared `./data` and `./reports` bind mounts, no `depends_on` (documented), images `python:3.11-slim-bookworm`, pinned `requirements.txt`, README Windows + Unix + `127.0.0.1` fallback. T044 AI-log audit, T046 spec re-analyze, and T047 presentation screenshots done 2026-08-23.

**Phase numbering:** assignment Phase 5 is this slice (tasks.md Phase 6, T043–T047). tasks.md Phase 5 is User Story 3 (insights), already complete.

## Drift log

| Date | Item | Resolution |
| --- | --- | --- |
| 2026-08-20 | Assignment wants `/spec-kit`; spec-kit CLI uses `.specify/` | Dual layout; `feature.json` points at `spec-kit/specs/001-used-cars-system` |
| 2026-08-20 | Phase 0 code is a shell only | Documented in spec Status and quickstart; US1–US3 tasks remain open |
| 2026-08-20 | Compose images not built during first Phase 0 session | Docker Desktop engine was not running. Retried when the engine was healthy: `docker compose build` succeeded; stubs and pytest ran in Compose. |
| 2026-08-20 | Acquisition spec said "API when credentials exist, otherwise manual file" | Refined to a fallback chain that prefers an existing local file, so a repeat run does not re-download ~1.5 GB. Recorded in spec.md, research.md R3, plan.md. |
| 2026-08-20 | Load approach unspecified for a ~1.5 GB CSV | Chunked pandas read applying the same pure cleaners per chunk (research.md R7). Rejected SQL-only loading to avoid duplicating cleaning rules outside tested Python. |
| 2026-08-20 | Validation was "row count > 0" and print-only | Added a 300,000-row floor, key-null and dtype checks, non-zero exit on failure, and `reports/pipeline_validation.md` as evidence. |
| 2026-08-20 | Numeric coercion let pandas pick the narrowest dtype | An all-integral chunk produced `int64`, so DuckDB created `price` as BIGINT and a later chunk holding `10000.50` would have clashed with it. `FLOAT_COLUMNS` are now forced to `float64`, matching the DOUBLE type in this document. Caught by a loader test asserting column types. |
| 2026-08-20 | Spec kept astronomical prices, deferring the problem to five analyses | Added a documented `MAX_PRICE` ceiling of 1,000,000 with its own drop count. Threshold to be re-verified against the real price distribution in the first full run and raised with a logged change if it catches genuine collector cars. |
| 2026-08-20 | Rows lacking an `id` were silently exempt from deduplication | Now counted and reported in the validation summary, so the assumption that `id` is always populated is proven rather than assumed. Fuzzy attribute matching was considered and rejected: genuine dealer listings share model, year, price, and region. |
| 2026-08-20 | An odometer ceiling was proposed alongside the price ceiling | Deferred by user decision. `odometer` is optional and its extremes will be excluded per-analysis in the mileage work instead. |
| 2026-08-20 | Per-rule drop counts read as source-level condition counts | A scan of the raw file found 53 prices above the ceiling where the report said 48; the difference is 5 rows already dropped for a missing `year` or `manufacturer`, since rules apply in order. Both numbers are correct for what they measure. The report now states that each row is counted once, by the first rule that dropped it. |
| 2026-08-20 | Price ceiling of 1,000,000 was an untested guess | Verified against the real dataset and kept. All 53 rows above it are garbage (1,111,111, 1,234,567, values in the billions), so no genuine collector car is lost. The user then opened the 48 ceiling-attributed listings to reinforce that decision; row-level review agreed with the counts. Rows without an `id` confirmed at zero, settling the dedup concern with evidence. Recorded in data-model.md. |
| 2026-08-20 | Dataset identifier was taken from the browser URL | `austinreese/craigslist-vehicles` is the web page slug; the API identifier is `austinreese/craigslist-carstrucks-data`. Kaggle answers an unknown slug with 403, which read as a credentials or consent problem and cost an investigation. Confirmed by listing files for both slugs with the same token: the URL slug 403s, the real one returns `vehicles.csv` at 1,447,955,215 bytes. No unit test can catch this — the correct value is only knowable from the live API — so the constant now carries a comment recording why the two differ. |
| 2026-08-20 | Spec assumed Kaggle issues a username and key pair | Kaggle's settings page now issues a single `KAGGLE_API_TOKEN` and labels the pair "Legacy API Credentials", so a user following the spec had no such pair to enter. Credential detection accepts either form, and the client pin moved from `kaggle==1.7.4.5` to `2.2.4`, the line that reads the token. `dataset_download_files` is unchanged between the two, so the download call was untouched. Found by the user against the live Kaggle UI, not by the tests, which mock the downloader. |
| 2026-08-20 | Validation raised instead of reporting when `price` was not numeric | Reading `min(price)` from a VARCHAR column returned strings and the threshold comparison aborted the run, so a schema fault produced a stack trace rather than a named failing check. The price checks now fail with the offending column type and the run still writes a report. Caught by a test that loads a deliberately mistyped table. |
| 2026-08-20 | First cleaning implementation rounded `year` to satisfy the integer cast | Rounding invented a model year the listing never stated (`2014.7` → `2015`), contradicting the spec's rule against inventing values, and an out-of-range value would overflow the cast and abort the run. Now a fractional or out-of-range year is treated as missing, so the required-field rule drops the row. Recorded in spec.md, data-model.md. |

| 2026-08-20 | First collector-trough query treated 2021 $200 ads as U-turns | A minimum year that is also the newest year is not a collector market. The query now requires both arms of the U (older and newer years more expensive) and a trough age of at least 15 years. That dropped Cadillac/Volkswagen/Mitsubishi 2021–2022 from the result. |

| 2026-08-21 | Insights payload listed pre-freeze candidate groups | Replaced with aggregates from the five frozen analyses plus a dataset summary. Lists capped at 15. Timeout 30s. Recorded in `contracts/stats-payload.md` and research.md R4. |

| 2026-08-21 | OpenAI 429 insufficient_quota printed a Streamlit traceback | Mapped rate-limit/quota (and other API status errors) to user-facing messages. Spec FR-009a. Caught in the client so the UI never shows `openai.RateLimitError`. |

| 2026-08-21 | Quota 429 shown as a network error | OpenAI SDK default retries turned insufficient_quota into APITimeoutError. Set `max_retries=0` so 429 maps to `QUOTA_EXCEEDED`. |

| 2026-08-21 | Title mismatch KPI counted only salvage and rebuilt | User asked to include `parts only` listed as excellent/like-new. Added to `PROBLEM_TITLES`. Volume is small (~20 premium rows) but the mismatch is the same kind. |

| 2026-08-23 | Title mismatch premium set omitted `new` | User asked to add `new` next to excellent/like-new. Same extreme claim; `good`/`fair` stay out. |
| 2026-08-23 | `analyze-report.md` still called analyses *candidates* and Phase 0 stubs | Re-ran the spec/plan/tasks check after US1–US3. Analyses are frozen; stubs are gone. Report rewritten; plan gate V and spec Status updated. |
| 2026-08-23 | Assignment “Phase 5” vs tasks.md Phase 5 | Assignment Phase 5 is Slice E (T043–T047 / tasks.md Phase 6). tasks.md Phase 5 is US3 insights. Documented here so graders do not look for a second insights slice. |

| 2026-08-24 | OpenAI project had no remaining credit for a live Insights call | User switched Generate Insights to Gemini `gemini-2.0-flash` (`GEMINI_API_KEY`). Same payload, parser, error cases, and cache. Recorded in spec.md FR-008, constitution 1.1.0, and `src/insights/client.py`. |
| 2026-08-24 | Live Generate Insights returned the generic Gemini API error | `gemini-2.0-flash` is retired (404 NOT_FOUND). Switched to `gemini-3.6-flash` (API replacement). Key was valid. Constitution 1.1.1. |
| 2026-08-24 | Insight bullets mashed prices into italic math | Streamlit markdown parsed `$3,400`…`$3,997` as KaTeX. Escape `$` (and other markdown) in insight copy before render. |
| 2026-08-24 | Component 3 needed named Gemini 400 / 403 / 404 errors | Added FR-009b. `INVALID_ARGUMENT`, `PERMISSION_DENIED`, and `NOT_FOUND` each get a dedicated Streamlit message instead of the generic API error. |
| 2026-08-25 | Live Gemini Insights errors needed a grader-facing record | User demonstrated all four Gemini Insights errors in the live UI (missing key, network, invalid response, generic API error). PNGs in `screenshots/gemini-*.png`. |

## Next change

All slices complete. Phase 4 Docker and Phase 5 evidence are committed. No further specified product work.
