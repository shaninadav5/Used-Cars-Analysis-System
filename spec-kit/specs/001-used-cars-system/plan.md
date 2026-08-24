# Implementation Plan: Used Cars End-to-End Analysis System

**Branch**: `001-used-cars-system` | **Date**: 2026-08-20 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `spec-kit/specs/001-used-cars-system/spec.md`

## Summary

Build a three-service Docker Compose system that (1) downloads/cleans Craigslist vehicle listings into DuckDB, (2) runs five original SQL analyses and writes a Markdown report with charts, and (3) exposes a Streamlit UI whose Generate Insights button sends aggregated stats to Gemini `gemini-3.6-flash`. Development is spec-kit SDD. Phase 0 of this plan is scaffold only.

## Technical Context

**Language/Version**: Python 3.11+ (images: `python:3.11-slim`; local toolchain may be 3.12)

**Primary Dependencies**: pandas, duckdb, matplotlib, seaborn, streamlit, google-genai, pytest, kaggle (optional at runtime)

**Storage**: DuckDB file `data/processed/vehicles.duckdb` (in-process, no DB server)

**Testing**: pytest unit tests only (`tests/unit/`)

**Target Platform**: Docker Compose on Windows 10+ / Linux; Streamlit on port 8501

**Project Type**: multi-service data analysis app (pipeline CLI + analysis CLI + Streamlit)

**Performance Goals**: Pipeline should finish the ~500k-row load on a typical laptop; Streamlit should stay responsive; insights payload under a few tens of KB

**Constraints**: No external DB server; no integration tests; no secrets or raw CSV in Git; original analyses only; clear AI error messages

**Scale/Scope**: ~500,000 listings; 3 Compose services; 5 analyses; 1 AI insights action

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Gate | Status | Notes |
| --- | --- | --- |
| I. Spec before code | PASS | Spec, plan, tasks, and change plan exist before pipeline/analysis logic |
| II. Three Dockerized components | PASS | `pipeline`, `analysis`, `app` in Compose |
| III. In-process DuckDB only | PASS | File-backed DuckDB, no server |
| IV. Unit tests only | PASS | `tests/unit/`; mocks for Kaggle/Gemini; no full CSV in pytest |
| V. Original analyses + honest failures | PASS | Five frozen original analyses in spec (research.md R5); three AI error cases specified |

Re-check after design: still PASS. Complexity Tracking is empty.

## Project Structure

### Documentation (this feature)

```text
spec-kit/
├── constitution.md
├── change-plan.md
└── specs/001-used-cars-system/
    ├── spec.md
    ├── plan.md
    ├── research.md
    ├── data-model.md
    ├── quickstart.md
    ├── tasks.md
    ├── checklists/requirements.md
    └── contracts/stats-payload.md
```

Runtime spec-kit copies also live under `.specify/` (CLI templates, scripts, constitution memory).

### Source Code (repository root)

```text
src/
├── pipeline/          # Component 1 — download, clean, load, validate
├── analysis/          # Component 2 — SQL analyses, charts, Markdown report
├── insights/          # Component 3 helpers — payload, Gemini client, parsing
├── app/               # Streamlit UI
└── common/            # shared messages and paths

tests/unit/
docker/
docker-compose.yml
requirements.txt
```

**Structure Decision**: Single Python package tree (`src/`) with three Compose services selecting different module entrypoints. Unit tests sit at repo root `tests/unit/` as required by the assignment (no `tests/integration/`).

## Phase 0 research (see research.md)

Decisions: Compose with three services and bind mounts; an acquisition fallback chain (local raw file → Kaggle API → re-check local → actionable exit); chunked CSV reading so a ~1.5 GB source stays within container memory; aggregated JSON for the model; assignment-facing docs in `spec-kit/` while keeping `.specify/` for authentic spec-kit.

## Phase 1 design

See `data-model.md`, `contracts/stats-payload.md`, and `quickstart.md`.

## Complexity Tracking

> No constitution violations.
