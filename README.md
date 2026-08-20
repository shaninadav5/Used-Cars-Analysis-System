# Used Cars Analysis System

End-to-end analysis of the [Craigslist Used Cars dataset](https://www.kaggle.com/datasets/austinreese/craigslist-vehicles) (~500,000 listings): Dockerized data pipeline into **DuckDB**, five **original** analyses with an auto-generated Markdown report, and **AI insights** from Streamlit via OpenAI `gpt-4o-mini`.

Development follows **Spec-Driven Development** with [GitHub spec-kit](https://github.com/github/spec-kit).

> **Status (Phase 1 complete):** the `pipeline` service downloads, cleans, loads, and validates for real — 426,880 source rows in, 377,748 loaded, all five checks passing. The five analyses and the live OpenAI calls are **not** implemented yet; `analysis` and `app` are still shells.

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

DuckDB is in-process (no database server), at `data/processed/vehicles.duckdb`.

## Prerequisites

- Docker Desktop (Compose v2), **running**
- Git
- A Kaggle API token **or** a manually downloaded dataset zip/CSV
- About 2 GB of free disk: a 275 MB download that unpacks to a 1.45 GB CSV
- Later: an OpenAI API key for the insights button

If `docker compose` says `Docker Desktop is unable to start`, open Docker Desktop from the Start menu and wait until it is healthy, then retry.

## Run the pipeline

```powershell
copy .env.example .env   # then put your KAGGLE_API_TOKEN in .env
docker compose run --rm pipeline
```

No Kaggle token? Download the dataset from the
[dataset page](https://www.kaggle.com/datasets/austinreese/craigslist-vehicles)
and drop the `.zip` or `.csv` into `data/raw/` instead. An existing file always
wins over the API, so the ~275 MB download happens at most once; later runs
reuse it and rebuild the table from scratch.

Expect roughly a minute of loading after the download. The run prints each
validation check and writes [`reports/pipeline_validation.md`](reports/pipeline_validation.md).

Exit codes: `0` loaded and valid, `1` loaded but a check failed, `2` no dataset
available.

## Run the UI

```powershell
docker compose up --build app
```

Open http://localhost:8501. The analysis service is still a stub:

```powershell
docker compose run --rm analysis
```

**Run order:** `pipeline` → `analysis` → `app`.

## Tests

Unit tests only (no Kaggle, no OpenAI, no full CSV):

```powershell
docker compose run --rm app pytest tests/unit -q
```

## Environment

See `.env.example`. Do not commit `.env`, Kaggle JSON, or the raw dataset.

| Variable | Used by | Notes |
| --- | --- | --- |
| `KAGGLE_API_TOKEN` | pipeline | Optional. One token from [Kaggle API settings](https://www.kaggle.com/settings/api) ("Generate New Token"). Without it, place the dataset zip or CSV in `data/raw/` yourself |
| `KAGGLE_USERNAME` / `KAGGLE_KEY` | pipeline | Legacy alternative to the token, from a `kaggle.json` created under "Legacy API Credentials". Set either form, not both |
| `OPENAI_API_KEY` | Generate Insights (later) | Required only for the AI insights button |
| `UC_DATA_DIR` | all | Optional override for the `data/` root; used by unit tests |
| `UC_REPORTS_DIR` | all | Optional override for the `reports/` root |
| `UC_DUCKDB_PATH` | all | Optional override for the DuckDB file path |

Compose mounts `./data` and `./reports` at `/app/data` and `/app/reports`, so the
default relative paths resolve to the same files on the host and in the containers.

### Data locations

| Path | Contents |
| --- | --- |
| `data/raw/` | Source dataset zip/CSV. Gitignored, reused across runs |
| `data/processed/vehicles.duckdb` | Cleaned `listings` table |
| `reports/` | Generated Markdown and charts |

## AI usage

All AI assistance during development is logged in [`AI_USAGE_LOG.md`](AI_USAGE_LOG.md).

## Screenshots

Running-system screenshots live in `screenshots/` and are captured as features land.

| Screenshot | Shows |
| --- | --- |
| `step0.1.png` | Streamlit **Data Pipeline** tab (Phase 0 shell) |
| `step0.2.png` | Streamlit **Original Analysis** tab (Phase 0 shell) |
| `step0.3.png` | Streamlit **AI Insights** tab with the Generate Insights button |
