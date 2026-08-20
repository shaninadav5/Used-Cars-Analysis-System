# Research: Used Cars End-to-End Analysis System

**Date**: 2026-08-20  
**Feature**: `001-used-cars-system`

## R1. Where graders will look for SDD

**Decision:** Keep authentic spec-kit under `.specify/` and Cursor skills under `.cursor/skills/`. Put the assignment-facing pack in `spec-kit/` (`constitution.md`, `change-plan.md`, `specs/`). Point `.specify/feature.json` at `spec-kit/specs/001-used-cars-system`.

**Why:** The rubric asks for a `/spec-kit` folder. GitHub spec-kit uses `.specify/` and `specs/`. Dual layout satisfies both without pretending the CLI was unused.

**Rejected:** Root-only `specs/` (graders might miss it). `spec-kit/` without `.specify/` (SDD would look handwritten and fake).

## R2. Compose topology

**Decision:** Three services — `pipeline` (batch), `analysis` (batch), `app` (Streamlit). Shared bind mounts `./data` and `./reports`.

**Why:** Maps 1:1 to the three scored components.

**Rejected:** One container with three scripts (weaker Docker score). A DuckDB server container (violates constitution).

## R3. Dataset acquisition

**Decision:** Try Kaggle API (`KAGGLE_USERNAME` / `KAGGLE_KEY`) when creds exist; otherwise require `data/raw/` zip or CSV. Never commit the dataset.

**Why:** Assignment allows API or manual. CI/graders may lack Kaggle.

## R4. Insights payload

**Decision:** Build a compact JSON of group-by aggregates (medians, counts, top mismatches). Cap list lengths. Do not send raw listings.

**Why:** 500k rows cannot fit a prompt; cost and latency would explode.

## R5. Original analyses

**Decision:** Freeze five *candidates* in the spec. Before writing production SQL, re-read the Kaggle page and popular notebooks and replace any that match public EDA.

**Why:** Originality is scored. Candidates are designed to be more specific than typical notebooks (controls, ratios, mismatches), but verification is mandatory.

## R6. Testing

**Decision:** pytest on tiny pandas/DuckDB fixtures and mocked HTTP. A Compose `test` profile is optional later; Phase 0 wires `tests/unit/` only.

**Why:** Unit tests only.
