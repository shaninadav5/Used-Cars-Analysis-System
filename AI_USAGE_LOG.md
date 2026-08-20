# AI Usage Log

Log of AI assistance while building this assignment. Each entry records the date, tool, intent, what was accepted, and what was changed by hand. Required deliverable.

---

## 2026-08-20 — Execution plan (Cursor Grok 4.6)

**Prompt intent:** Turn the assignment brief into a step-by-step plan. Do **not** start the project. Call out work that must run in parallel (README, AI usage log, SDD, git history).

**AI produced:** Phased plan (Phase 0 SDD/scaffold through pipeline, original analyses, AI insights, Docker polish, docs). Dual spec-kit layout (`.specify/` + assignment `spec-kit/`). Always-on tracks for git, README, and this log.

**Accepted:** Overall phase split, three Compose services, unit-tests-only, originality check before SQL, living README/AI log.

**Changed by hand:** User decided when to start (“LETS START STEP 0”) and that implementation must wait for this Phase 0 slice.

---

## 2026-08-20 — Phase 0 SDD + Compose shell (Cursor Grok 4.6)

**Prompt intent:** Execute Phase 0 only: spec-kit constitution/spec/plan/tasks, git, Docker Compose skeleton, Streamlit shell, README and AI log. No pipeline/analysis logic.

**AI produced:**

- `specify init --here --integration cursor-agent --script ps` (CLI already installed as `specify-cli` 0.16.6.dev0)
- Constitution v1.0.0 (copied to `.specify/memory/` and `spec-kit/`)
- Feature pack under `spec-kit/specs/001-used-cars-system/` (spec, plan, research, data-model, contracts, quickstart, tasks, checklist, analyze report)
- `spec-kit/change-plan.md`
- Docker Compose with `pipeline`, `analysis`, `app`; Streamlit three-tab shell; pipeline/analysis stubs; pytest unit tests for stubs/messages
- README skeleton

**Accepted:** Dual SDD layout; five *candidate* analyses in the spec (to be verified against Kaggle notebooks later); error-message constants defined early for tests.

**Changed by hand / project constraints:** No live Kaggle or OpenAI in Phase 0. Python images are 3.11-slim even though the host has Python 3.12 (assignment is 3.11+). Windows `python` stub on PATH was avoided; `py -3` / `specify.exe` used instead.

**Verification (first session):** Host `pytest tests/unit` passed. `docker compose build` failed because Docker Desktop was installed but the engine was not running (`Docker Desktop is unable to start`).

---

## 2026-08-20 — Phase 0 Docker retry and git history (Cursor Grok 4.6)

**Prompt intent:** Review existing Phase 0 work after the Docker failure, then continue until the Phase 0 exit gate is met.

**AI produced:** Confirmed SDD pack and Compose shell were already written. Added `reports/.gitkeep`, `.dockerignore`, Streamlit headless flags. Built three Compose images once Docker Desktop was running. Ran `pipeline` and `analysis` stubs (exit 0), `pytest` in the `app` image (3 passed), and `docker compose up app` (HTTP 200 on port 8501). First git commit: spec-kit artifacts only.

**Accepted:** Spec-before-code commit order. Bind-mount `./data` and `./reports`. No pipeline/analysis logic in this slice.

**Changed by hand / project constraints:** Did not write `git config` (no global identity on this machine). Used one-shot `GIT_AUTHOR_*` env vars for commits. Headless Edge screenshot of Streamlit captured the loading skeleton, not the finished tabs — a real UI screenshot still needs a browser capture.

**Verification:** `docker compose build` succeeded; stubs exit 0; unit tests 3 passed in Docker; Streamlit serving on http://localhost:8501.

---

## 2026-08-20 — Phase 1 step 1: pipeline spec update (Cursor, Claude Opus 5)

**Prompt intent:** Review the Phase 1 plan, then — before writing any pipeline code — record the dataset acquisition fallback chain and hardening decisions in the spec-kit artifacts. Work step by step with approval between steps.

**AI produced:** Review of the Phase 1 plan with five suggested additions (chunked reading, non-zero exit on validation failure, a real row-count floor, table replacement on re-run, a validation report artifact). Then a documentation-only change: acquisition fallback chain, local-file precedence, `description` exclusion, load/re-run rules, and validation thresholds in `spec.md`; ten US1 acceptance scenarios; new `FR-001a`/`FR-002a`/`FR-002b`/`FR-003`/`FR-004a`/`FR-004b`; validation contract and `pipeline_validation.md` in `data-model.md`; research entries R3 (revised) and R7 (chunked load); expanded tasks T013–T022a; change-plan drift entries.

**Accepted:** Fallback chain preferring an existing local raw file. Chunked pandas read with the same pure cleaners per chunk. 300,000-row validation floor as a sanity threshold. Non-zero exit on validation failure.

**Changed by hand / user decisions:** The user asked whether "API first, then file" was viable; the order was inverted to check the local file first to avoid re-downloading ~1.5 GB, after explaining that grader-visible behavior is unchanged. The user also required step-by-step approval, so Phase 1 was split into seven approved steps with this spec-only change as step 1.

**Rejected:** Loading the CSV entirely via DuckDB `read_csv_auto` — faster, but it would move cleaning rules into SQL and duplicate the tested Python logic.

**Verification:** No code changed in this step. Spec, plan, research, data-model, tasks, and change-plan are mutually consistent; `git status` shows Markdown edits only.

---

## 2026-08-20 — Phase 1 step 2: foundational helpers (Cursor, Claude Opus 5)

**Prompt intent:** Implement T009–T012 only — shared path helpers, pipeline error messages, unit tests — then stop for approval. No cleaning, acquisition, load, or validation logic.

**AI produced:** `src/common/paths.py` with environment-overridable data/reports/DuckDB locations, `ensure_dirs()`, and `find_raw_files()` (skips empty files, largest first). Pipeline message constants (`DATASET_NOT_FOUND`, `KAGGLE_DOWNLOAD_FAILED`, `USING_LOCAL_FILE`, `USING_KAGGLE_DOWNLOAD`, `VALIDATION_PASSED`, `VALIDATION_FAILED`). `tests/unit/test_common.py` with 14 tests. README environment and data-location tables.

**Accepted:** Env-var overrides so tests redirect into `tmp_path` instead of touching the repo. Reading environment at call time rather than import time, so `monkeypatch` works.

**Changed by hand / corrections found while working:** Compose mounted `./data` at `/data` while `working_dir` was `/app`, so a relative `data/processed/...` path inside a container would have written to an unmounted directory and the DuckDB file would have vanished with the container. Remounted at `/app/data` and `/app/reports` for all three services so the spec's relative paths are literally correct in both places. Skipped rebuilding images to run tests in Docker for this step; verified on the host instead, since the image copies `src/` at build time.

**Verification:** `py -3 -m pytest tests/unit -q` → 17 passed (3 Phase 0 + 14 new). No network, no dataset, no DuckDB required.

---

## How to add entries

For every later AI session, append:

1. Date and tool  
2. What you asked for  
3. What the model wrote  
4. What you kept  
5. What you rejected or rewrote yourself  
