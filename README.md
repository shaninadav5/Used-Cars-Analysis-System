# Used Cars Analysis System

End-to-end analysis of the [Craigslist Used Cars dataset](https://www.kaggle.com/datasets/austinreese/craigslist-vehicles) (~500,000 listings): Dockerized data pipeline into **DuckDB**, five **original** analyses with an auto-generated Markdown report, and **AI insights** from Streamlit via OpenAI `gpt-4o-mini`.

Development follows **Spec-Driven Development** with [GitHub spec-kit](https://github.com/github/spec-kit).

> **Status (Phase 0 complete):** SDD artifacts and a Compose shell are verified. Open http://localhost:8501 after `docker compose up app`. Download/load, analyses, and live OpenAI calls are **not** implemented yet.

## Spec-kit / SDD

Graders: start in **`spec-kit/`**.

| Artifact | Path |
| --- | --- |
| Constitution | `spec-kit/constitution.md` |
| Change plan | `spec-kit/change-plan.md` |
| Feature spec, plan, tasks | `spec-kit/specs/001-used-cars-system/` |

The spec-kit CLI also created `.specify/` (templates, scripts, constitution memory) and Cursor skills under `.cursor/skills/` (`/speckit-constitution`, `/speckit-specify`, …). `.specify/feature.json` points at the assignment feature directory.

## Architecture (three Compose services)

1. **`pipeline`** — download (Kaggle API or local file), clean, load DuckDB, validate  
2. **`analysis`** — five original SQL analyses, charts, Markdown report  
3. **`app`** — Streamlit UI (report + **Generate Insights**)

DuckDB is in-process (no database server). File path (later): `data/processed/vehicles.duckdb`.

## Prerequisites

- Docker Desktop (Compose v2), **running**
- Git
- Later: Kaggle account **or** a manual dataset zip/CSV; OpenAI API key

If `docker compose` says `Docker Desktop is unable to start`, open Docker Desktop from the Start menu and wait until it is healthy, then retry.

## Run (Phase 0 shell)

```powershell
copy .env.example .env
docker compose up --build app
```

Open http://localhost:8501

Stubs for the other components:

```powershell
docker compose run --rm pipeline
docker compose run --rm analysis
```

**Later run order (when implemented):** pipeline → analysis → `docker compose up app`.

## Tests

Unit tests only (no Kaggle, no OpenAI, no full CSV):

```powershell
docker compose run --rm app pytest tests/unit -q
```

## Environment

See `.env.example`. Do not commit `.env`, Kaggle JSON, or the raw dataset.

| Variable | Used by |
| --- | --- |
| `KAGGLE_USERNAME` / `KAGGLE_KEY` | pipeline (later) |
| `OPENAI_API_KEY` | Generate Insights (later) |

## AI usage

All AI assistance during development is logged in [`AI_USAGE_LOG.md`](AI_USAGE_LOG.md).

## Screenshots

Running-system screenshots live in `screenshots/` and are captured as features land.

| Screenshot | Shows |
| --- | --- |
| `step0.1.png` | Streamlit **Data Pipeline** tab (Phase 0 shell) |
| `step0.2.png` | Streamlit **Original Analysis** tab (Phase 0 shell) |
| `step0.3.png` | Streamlit **AI Insights** tab with the Generate Insights button |
