# Quickstart: Used Cars Analysis System

**Date**: 2026-08-20  
**Status**: Phase 0 — Compose shell verified (`docker compose up app` → http://localhost:8501). Pipeline download/load, analyses, and live OpenAI calls are not implemented yet.

## Prerequisites

- Docker Desktop (or Docker Engine + Compose v2)
- Git
- Optional later: Kaggle account, OpenAI API key

## Configure environment

```powershell
copy .env.example .env
```

Edit `.env` when implementing later phases. Phase 0 does not require real keys.

## Run the UI shell

```powershell
docker compose up --build app
```

Open http://localhost:8501 — three sections (pipeline, analysis, insights) in placeholder form.

## Run the other services (stubs in Phase 0)

```powershell
docker compose run --rm pipeline
docker compose run --rm analysis
```

Each prints that the real work is not implemented yet and exits 0.

## Unit tests (later: inside the same Python env / image)

```powershell
docker compose run --rm app pytest tests/unit -q
```

On the host (optional, if dependencies are installed):

```powershell
py -3 -m pytest tests/unit -q
```

## Full product run order (after later phases)

1. Place dataset or Kaggle creds  
2. `docker compose run --rm pipeline`  
3. `docker compose run --rm analysis`  
4. `docker compose up app`
