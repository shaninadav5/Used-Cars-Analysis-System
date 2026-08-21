# Used Cars Analysis System

End-to-end analysis of the [Craigslist Used Cars dataset](https://www.kaggle.com/datasets/austinreese/craigslist-vehicles) (~500,000 listings): Dockerized data pipeline into **DuckDB**, five **original** analyses with an auto-generated Markdown report, and **AI insights** from Streamlit via OpenAI `gpt-4o-mini`.

**Supported run path: `docker-compose.yml` only.** Host Python is optional for pytest. Three services: `pipeline`, `analysis`, `app`.

Development follows **Spec-Driven Development** with [GitHub spec-kit](https://github.com/github/spec-kit).

> **Status:** `pipeline` loads 377,748 listings; **Data Pipeline** shows the validation report; **Original Analysis** shows the five-analysis Markdown report; **AI Insights** sends aggregates to `gpt-4o-mini`.

## Spec-kit / SDD

Graders: start in **`spec-kit/`**.

| Artifact | Path |
| --- | --- |
| Constitution | `spec-kit/constitution.md` |
| Change plan | `spec-kit/change-plan.md` |
| Feature spec, plan, tasks | `spec-kit/specs/001-used-cars-system/` |

The spec-kit CLI also created `.specify/` (templates, scripts, constitution memory) and Cursor skills under `.cursor/skills/` (`/speckit-constitution`, `/speckit-specify`, …). `.specify/feature.json` points at the assignment feature directory.

## Architecture (three Compose services)

| Service | Role | Command |
| --- | --- | --- |
| **`pipeline`** | Download (Kaggle API or local file), clean, load DuckDB, validate | `docker compose run --rm pipeline` |
| **`analysis`** | Five original SQL analyses, charts, Markdown report | `docker compose run --rm analysis` |
| **`app`** | Streamlit UI (pipeline report, analysis report, Generate Insights) | `docker compose up --build app` |

All three share one Compose network (`used-cars`) and the same host folders: `./data` → `/app/data`, `./reports` → `/app/reports`. DuckDB is in-process (no database server) at `data/processed/vehicles.duckdb`.

**Run order:** `pipeline` → `analysis` → `app`. There is no `depends_on` from `app` to the batch jobs: those services exit when finished, and wiring them as dependencies would re-run the ~1.5 GB load every time the UI starts.

## Prerequisites

- Docker Desktop (Compose v2), **running**
- Git
- A Kaggle API token **or** a manually downloaded dataset zip/CSV
- About 2 GB of free disk: a 275 MB download that unpacks to a 1.45 GB CSV
- An OpenAI API key for the **Generate Insights** button (needs remaining API credit)

If `docker compose` says `Docker Desktop is unable to start`, open Docker Desktop from the Start menu and wait until it is healthy, then retry.

## Clean machine (README-only)

On a new clone, with Docker, Kaggle data or token, and keys:

### Windows (PowerShell)

```powershell
copy .env.example .env
notepad .env
# set KAGGLE_API_TOKEN and/or leave blank and drop the dataset into data\raw\
# set OPENAI_API_KEY for Generate Insights

docker compose run --rm pipeline
docker compose run --rm analysis
docker compose up --build app
```

Open http://localhost:8501

### Unix (macOS / Linux)

```sh
cp .env.example .env
# edit .env (same variables as above)

docker compose run --rm pipeline
docker compose run --rm analysis
docker compose up --build app
```

Open http://localhost:8501

No Kaggle token? Download the dataset from the
[dataset page](https://www.kaggle.com/datasets/austinreese/craigslist-vehicles)
and drop the `.zip` or `.csv` into `data/raw/` instead. An existing file always
wins over the API, so the ~275 MB download happens at most once; later runs
reuse it and rebuild the table from scratch.

**UI already built, data already loaded:** `docker compose up app` (add `--build` after code changes). Recreate `app` after changing `OPENAI_API_KEY` in `.env`.

## Pipeline details

Expect roughly a minute of loading after the download. The run prints each
validation check and writes [`reports/pipeline_validation.md`](reports/pipeline_validation.md).

Exit codes: `0` loaded and valid, `1` loaded but a check failed, `2` no dataset
available.

## Analysis details

Writes [`reports/original_analysis.md`](reports/original_analysis.md) and five PNGs under `reports/charts/`. Exit codes: `0` report written, `2` no DuckDB warehouse (run the pipeline first).

The Streamlit **Data Pipeline** tab shows the validation report. **Original Analysis** shows the generated report and charts. **AI Insights** calls `gpt-4o-mini` with aggregated stats. A successful run is cached in `reports/last_insights.json` so you can demo the bullets without a second paid call. Refresh the tabs after re-running `pipeline` or `analysis`.

## Tests

Unit tests only (no Kaggle, no OpenAI, no full CSV):

```powershell
docker compose run --rm app pytest tests/unit -q
```

Same command on Unix. Images are Python **3.11** (`python:3.11-slim-bookworm`); dependencies are pinned in `requirements.txt`.

## Environment

See `.env.example`. Do not commit `.env`, Kaggle JSON, or the raw dataset.

| Variable | Used by | Notes |
| --- | --- | --- |
| `KAGGLE_API_TOKEN` | pipeline | Optional. One token from [Kaggle API settings](https://www.kaggle.com/settings/api) ("Generate New Token"). Without it, place the dataset zip or CSV in `data/raw/` yourself |
| `KAGGLE_USERNAME` / `KAGGLE_KEY` | pipeline | Legacy alternative to the token, from a `kaggle.json` created under "Legacy API Credentials". Set either form, not both |
| `OPENAI_API_KEY` | Generate Insights | Required for the AI Insights button. Copy `.env.example` to `.env`, set the key, and restart `app`. The OpenAI project must have remaining credit |
| `UC_DATA_DIR` | all | Optional override for the `data/` root; used by unit tests |
| `UC_REPORTS_DIR` | all | Optional override for the `reports/` root |
| `UC_DUCKDB_PATH` | all | Optional override for the DuckDB file path |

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
| `step3.1.png` | Part 3 error: missing `OPENAI_API_KEY` |
| `step3.2.png` | Part 3 error: OpenAI quota exceeded |
| `step3.3.png` | Part 3 error: could not reach the OpenAI API |
| `step3.4.png` | Part 3 error: OpenAI API returned an error |
| `step3.5.png` | Part 3 success: pytest unit tests passed |
| `insights.png` | **AI Insights** with trend, anomaly, and correlation bullets |
| `insights-missing-key.png` | **AI Insights** missing-`OPENAI_API_KEY` message |
