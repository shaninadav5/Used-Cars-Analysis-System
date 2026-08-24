# Quickstart: Used Cars Analysis System

**Date**: 2026-08-20  
**Status**: Pipeline, original-analysis report, and Generate Insights are implemented. Supported run path is `docker-compose.yml` only (`pipeline` → `analysis` → `app`).

## Prerequisites

- Docker Desktop (or Docker Engine + Compose v2)
- Git
- Optional later: Kaggle account, Gemini API key from Google AI Studio

## Configure environment

```powershell
copy .env.example .env
```

Edit `.env`: `KAGGLE_API_TOKEN` (or a local file in `data/raw/`) for the pipeline; `GEMINI_API_KEY` for Generate Insights.

## Run (Compose only)

Windows:

```powershell
copy .env.example .env
docker compose run --rm pipeline
docker compose run --rm analysis
docker compose up --build app
```

Unix:

```sh
cp .env.example .env
docker compose run --rm pipeline
docker compose run --rm analysis
docker compose up --build app
```

Open http://127.0.0.1:8501/ (`localhost` often fails in isolated Windows browsers). **Data Pipeline** shows `reports/pipeline_validation.md`; **Original Analysis** shows the generated report and charts after those services have been run.

## Unit tests (later: inside the same Python env / image)

```powershell
docker compose run --rm app pytest tests/unit -q
```

On the host (optional, if dependencies are installed):

```powershell
py -3 -m pytest tests/unit -q
```

## Full product run order

1. Place dataset or Kaggle creds  
2. `docker compose run --rm pipeline`  
3. `docker compose run --rm analysis`  
4. `docker compose up app`
