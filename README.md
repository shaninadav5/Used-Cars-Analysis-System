# Used Cars Analysis System

End-to-end analysis of the [Craigslist Used Cars dataset](https://www.kaggle.com/datasets/austinreese/craigslist-vehicles) (~500,000 listings): Dockerized data pipeline into **DuckDB**, five **original** analyses with an auto-generated Markdown report, and **AI insights** from Streamlit via Gemini `gemini-3.6-flash`.

**Supported run path: `docker-compose.yml` only.** Host Python is optional for pytest. Three services: `pipeline`, `analysis`, `app`.

Development follows **Spec-Driven Development** with [GitHub spec-kit](https://github.com/github/spec-kit).

> **Status:** `pipeline` loads 377,748 listings; **Data Pipeline** shows the validation report; **Original Analysis** shows the five-analysis Markdown report; **AI Insights** sends aggregates to Gemini `gemini-3.6-flash`. All four Gemini Insights errors were handled in the live UI (missing API key, network, invalid response, and generic API error). Assignment Phase 5 evidence is in `screenshots/` and `AI_USAGE_LOG.md`.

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
- A Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey) for the **Generate Insights** button

If `docker compose` says `Docker Desktop is unable to start`, open Docker Desktop from the Start menu and wait until it is healthy, then retry.

## Clean machine (README-only)

On a new clone, with Docker, Kaggle data or token, and keys:

### Windows (PowerShell)

```powershell
# 1. Clone the project and enter its directory
git clone https://github.com/shaninadav5/Used-Cars-Analysis-System.git
cd Used-Cars-Analysis-System

# 2. Prepare the personal configuration file and insert keys (or place the dataset file manually)
copy .env.example .env
notepad .env

# 3. Run the pipeline and analysis steps via Docker
docker compose run --rm pipeline
docker compose run --rm analysis

# 4. Bring up the application (interface)
docker compose up --build app
```



### Windows (PowerShell)

```powershell
copy .env.example .env
notepad .env
# set KAGGLE_API_TOKEN and/or leave blank and drop the dataset into data\raw\
# set GEMINI_API_KEY for Generate Insights

docker compose run --rm pipeline
docker compose run --rm analysis
docker compose up --build app
```

Open http://127.0.0.1:8501/

### Unix (macOS / Linux)

```sh
cp .env.example .env
# edit .env (same variables as above)

docker compose run --rm pipeline
docker compose run --rm analysis
docker compose up --build app
```

Open http://127.0.0.1:8501/

No Kaggle token? Download the dataset from the
[dataset page](https://www.kaggle.com/datasets/austinreese/craigslist-carstrucks-data)
and drop the `.zip` or `.csv` into `data/raw/` instead. An existing file always
wins over the API, so the ~275 MB download happens at most once; later runs
reuse it and rebuild the table from scratch.

**UI already built, data already loaded:** `docker compose up app` (add `--build` after code changes). Recreate `app` after changing `GEMINI_API_KEY` in `.env`.

## Pipeline details

Expect roughly a minute of loading after the download. The run prints each
validation check and writes [`reports/pipeline_validation.md`](reports/pipeline_validation.md).

Exit codes: `0` loaded and valid, `1` loaded but a check failed, `2` no dataset
available.

## Analysis details

Writes [`reports/original_analysis.md`](reports/original_analysis.md) and five PNGs under `reports/charts/`. Exit codes: `0` report written, `2` no DuckDB warehouse (run the pipeline first).

The Streamlit **Data Pipeline** tab shows the validation report. **Original Analysis** shows the generated report and charts. **AI Insights** calls Gemini `gemini-3.6-flash` with aggregated stats. Named errors cover missing key, network, invalid JSON, quota, plus Gemini HTTP 400 / 403 / 404. A successful run is cached in `reports/last_insights.json` so you can demo the bullets without a second paid call. Refresh the tabs after re-running `pipeline` or `analysis`.

## Tests

Unit tests only (no Kaggle, no Gemini, no full CSV):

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
| `GEMINI_API_KEY` | Generate Insights | Required for the AI Insights button. Copy `.env.example` to `.env`, set the key from [Google AI Studio](https://aistudio.google.com/apikey), and restart `app` |
| `UC_SIMULATE_INSIGHTS_ERROR` | Generate Insights | Demo only. Set to `network`, `missing`, or `invalid`, then recreate `app`. Leave blank for a real Gemini call |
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

Running-system screenshots live in `screenshots/`. All four Gemini Insights errors were captured in the live app. Older OpenAI error shots are `OPENAI-step3.1`–`OPENAI-step3.4`.

| Screenshot | Shows |
| --- | --- |
| `step1.1.png` | **Data Pipeline** after the real load: validation passed |
| `step1.2.png` | Post-load checks: 377,748 rows, all five PASS |
| `step2.1.png` | **Original Analysis** report heading |
| `step2.1b.png` | Analysis 1 SQL section (collapsed query) |
| `step2.2.png` | Analysis 1 KPI (20 brands; Ford 1985 / Porsche 2005) and trough chart |
| `step2.3.png` | Analysis 2 KPI (4WD +88.5% vs FWD at 150k+) |
| `step2.3-chart.png` | Analysis 2 drivetrain box plot |
| `step2.4.png` | Analysis 3 F-150 state premium (UT +12.8%, MD −13.9%) |
| `step2.5.png` | Analysis 4 dealer tax (+103.3% average) |
| `step2.6.png` | Analysis 5 mismatch 4.14% (4,613 of 111,447) and heatmap |
| `collector_tipping_age.png` | Chart file for analysis 1 |
| `price_per_mile_by_drivetrain.png` | Chart file for analysis 2 |
| `state_model_premium.png` | Chart file for analysis 3 |
| `dealer_vs_owner.png` | Chart file for analysis 4 |
| `title_condition_mismatch.png` | Chart file for analysis 5 |
| `OPENAI-step3.1.png` | Part 3 error (OpenAI, historical): missing API key |
| `OPENAI-step3.2.png` | Part 3 error (OpenAI, historical): quota exceeded |
| `OPENAI-step3.3.png` | Part 3 error (OpenAI, historical): could not reach the API |
| `OPENAI-step3.4.png` | Part 3 error (OpenAI, historical): API returned an error |
| `step3.5.png` | Part 3 success: pytest unit tests passed |
| `step5.1.png` | **AI Insights** tab with Generate Insights and cache note |
| `step5.2.png` | Cached trend, anomaly, and correlation bullets |
| `insights.png` | **AI Insights** with trend, anomaly, and correlation bullets |
| `insights-missing-key.png` | **AI Insights** missing-`OPENAI_API_KEY` message (historical) |
| `gemini-missing-api-key.png` | Gemini error: missing `GEMINI_API_KEY` |
| `gemini-network-error.png` | Gemini error: could not reach the API |
| `gemini-invalid-response.png` | Gemini error: invalid / unreadable model response |
| `gemini-api-error.png` | Gemini error: generic API error (key or plan) |
