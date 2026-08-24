# AI Usage Log

Log of AI assistance while building this assignment. Each entry records the date, tool, intent, what was accepted, and what was changed by hand. Required deliverable.

**Audit (2026-08-23):** Every Cursor session from the Phase 0 plan through assignment Phase 5 is listed below. Entries include what the model proposed, what was kept, and what the user rejected or rewrote (year rounding, dataset slug, quota-vs-timeout, title-mismatch `parts only` / `new`). No session was found that produced committed behavior without a log line. Generate Insights was later switched to Gemini (2026-08-24).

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

## 2026-08-20 — Phase 1 step 3: cleaning functions (Cursor, Claude Opus 5)

**Prompt intent:** Implement `src/pipeline/clean.py` as pure functions with unit tests on tiny fake DataFrames (T013–T015, T018). Explain the approach to missing values, type conversion, and the `price <= 0` rule before writing it.

**AI produced:** Seven pure rules — `drop_excluded_columns`, `coerce_types`, `normalize_text`, `drop_missing_required`, `drop_non_positive_price`, `drop_exact_duplicates`, `drop_duplicate_ids` — plus `clean_chunk` composing them and a `CleanStats` dataclass that sums across chunks. 21 tests in `tests/unit/test_cleaning.py`.

**Accepted:** Coercing types *before* dropping missing values, so unparseable values ("abc" as a price) are caught by one rule instead of reaching DuckDB as nulls. Separate drop counts per rule for the validation report. Keeping absurdly high prices, since the spec only mandates removing `price <= 0`.

**Design decisions made while writing, not taken from the model's first instinct:**

- Trimming text with `.str.strip()` would silently blank any object column holding non-strings, so a `map` over values that only touches `str` instances is used instead.
- `year` is coerced through `round()` before `astype("Int64")`; pandas raises on casting a non-integral float directly.
- `drop_duplicate_ids` ignores null ids. Plain `drop_duplicates(subset=["id"])` treats several nulls as equal and would delete valid listings that simply lack an id.
- `posting_date` is parsed with `utc=True` because this dataset stores mixed timezone offsets; naive and aware timestamps in one column break later comparisons.

**Verification:** `py -3 -m pytest tests/unit -q` → 38 passed. No I/O, no DuckDB, no network in these tests.

---

## 2026-08-20 — Model year handling corrected (Cursor, Claude Opus 5)

**Prompt intent:** The user questioned the rounding of `year` — "isn't that a problem? Is it rounding down or up? How do we know what the car's year is then?"

**What the review found:** The AI's own step-3 code called `.round()` before casting `year` to a nullable integer, purely to stop pandas raising on a non-integral float. Effect: `2014.7` silently became `2015`, and pandas' banker's rounding sent `2014.5` to `2014` but `2015.5` to `2016`. That fabricates a model year the listing never stated, which contradicts the spec's own rule that analyses must exclude missing data "rather than inventing values." A second latent bug sat behind the same line: a value like `1e20` exceeds 64-bit integer range, so the cast would have thrown and killed the run after minutes of loading.

**Fix applied (spec first, then code):** `spec.md` and `data-model.md` now state that `year` must be a whole number between 1900 and the next calendar year, and that anything else counts as missing. `coerce_types` delegates to `_coerce_model_year`, which nulls fractional and out-of-range values so the required-field rule drops those rows. Added 11 tests covering `2014.7`, `2014.5`, `2015.5`, `1899`, `3000`, `0`, `1e20`, the valid `1900`/`2014`/next-year cases, and the row actually being dropped by `clean_chunk`.

**Accepted from the AI:** The diagnosis and the null-instead-of-round approach. **Directed by the user:** noticing that rounding was indefensible in the first place — the AI had written it as a convenience and moved on.

**Verification:** `py -3 -m pytest tests/unit -q` → 50 passed. Real rows are unaffected: `year` arrives as `2014.0` in the CSV and is already whole, so this only changes what happens to garbage.

---

## 2026-08-20 — Price ceiling and deduplication policy (Cursor, Claude Opus 5)

**Prompt intent:** The user proposed two rule changes: a smarter deduplication policy and an upper price ceiling, and asked whether they were correct.

**What the AI pushed back on:** The user's first draft of the dedup rule included fuzzy matching on vehicle attributes (price, year, model) for rows lacking an `id`. Rejected with a concrete reason: a dealer posting four identical trucks at one price produces four legitimate rows, and deleting three would bias the geographic and drivetrain analyses that depend on listing counts. Counter-proposal: count and report rows lacking an `id` rather than guessing. The user then revised the proposal to match, and chose to drop fuzzy matching entirely.

**What the user was right about:** Leaving billion-dollar listings in the table was a defect in the AI's earlier spec, which had punted the problem to "analyses MAY winsorize." A documented ceiling in the pipeline is cleaner and more transparent.

**Corrections the AI made to the user's mechanics:** The proposal suggested setting out-of-range prices to `NaN`; that would either fail the "no nulls in price" validation check or be silently re-dropped by the required-field rule, so it is an explicit filter with its own drop count instead.

**Implemented (spec first, then code):** `MAX_PRICE = 1_000_000` with `drop_price_above_ceiling`, `count_missing_ids`, two new `CleanStats` fields, three new acceptance scenarios (12–14), `FR-002c`/`FR-002d`, a price-ceiling validation check, and four drift-log entries. 11 new tests.

**Rejected by user decision:** an equivalent `odometer` ceiling. Logged as deferred, to be handled as a per-analysis exclusion.

**A test the AI got wrong:** `test_missing_ids_are_counted_and_kept` initially built two rows that were byte-identical, so the exact-duplicate rule correctly collapsed them and the assertion failed. The code was right; the fixture was wrong. Fixed by giving the rows distinct URLs, and the collapsing behavior was pinned in its own test.

**Verification:** `py -3 -m pytest tests/unit -q` → 59 passed.

---

## 2026-08-20 — Phase 1 step 4: acquisition (Cursor, Claude Opus 5)

**Prompt intent:** Implement `src/pipeline/acquire.py` — the pure source resolver plus the Kaggle download wrapper — tested with mocks and no network (T016a, T017).

**AI produced:** `resolve_source()` as a pure function over two booleans returning a source plus a human-readable reason; `has_kaggle_credentials()` accepting an injected environment; `download_from_kaggle()`; and `acquire_dataset()` implementing the chain with an injectable `downloader` so tests never touch the network. `DatasetUnavailableError` carries the whole log so the user sees why each link failed. 16 tests in `tests/unit/test_acquire.py`.

**Accepted:** Dependency injection for the downloader and the environment instead of monkeypatching internals — the tests read as behavior, not as implementation details.

**Non-obvious decisions made while writing:**

- `import kaggle` authenticates as an import side effect and raises when credentials are absent, which would have broken the manual-file path for anyone without a Kaggle account. The import is therefore inside the download function, where the failure is caught like any other download error.
- A download that "succeeds" but leaves no usable file is treated as a failure. Without this the pipeline would continue into loading with nothing to load.
- After a failed download the raw directory is re-checked, so a file from an earlier run is still usable. Tested with a downloader that writes a file and *then* raises, which is what a 403-after-partial-write looks like.
- Empty files never count as a dataset (`find_raw_files` from step 2), so an interrupted download is not mistaken for data.

**Verification:** `py -3 -m pytest tests/unit -q` → 77 passed. No network in any test; the real Kaggle client is never imported during the suite.

---

## 2026-08-20 — Phase 1 step 5: chunked DuckDB load (Cursor, Claude Opus 5)

**Prompt intent:** Implement `src/pipeline/load.py` — chunked read, `description` excluded, table replaced on re-run, cross-chunk deduplication — with unit tests on a tiny DuckDB file (T016b, T019).

**AI produced:** `read_chunks()` handling `.csv`, `.csv.gz`, and `.zip` (streaming the largest CSV member rather than extracting), `load_csv_to_duckdb()` dropping the table up front and appending cleaned chunks, `deduplicate_across_chunks()` doing the SQL passes, and a `LoadResult` carrying counts for the validation report. 18 tests in `tests/unit/test_load.py`.

**Accepted:** Reading every column as text with `usecols` filtering `description` at parse time, so the largest field is never materialised. Passing the database path as an argument so tests write to `tmp_path`.

**Bug the tests caught, which the AI had introduced and had explicitly claimed to have avoided:** `pd.to_numeric` narrows an all-integral column to `int64`, so a first chunk of whole-dollar prices made DuckDB create `price` as BIGINT, and a later chunk containing `10000.50` would have collided with that column type. The earlier claim that "reading as text prevents chunk dtype drift" was only half true — coercion reintroduced it. Fixed by forcing `float64` on `price`, `odometer`, `lat`, and `long`, which also matches the DOUBLE type already written in `data-model.md`. Pinned by a cleaning test on dtype and a loader test that puts a whole price and a decimal price in separate chunks.

**Other non-obvious decisions:** null `id` values are exempted from the SQL id-dedup pass, because `PARTITION BY` groups all NULLs into one partition and would have collapsed them to a single row. A source where nothing survives cleaning still leaves an empty table, so validation reports a row count of zero instead of failing on a missing table.

**A test the AI wrote badly:** the `LoadResult` defaults test used a walrus operator inside a keyword argument, which is a syntax error. Rewritten.

**Verification:** `py -3 -m pytest tests/unit -q` → 98 passed. No dataset, no network; the largest fixture is seven rows.

---

## 2026-08-20 — Phase 1 step 6: post-load validation (Cursor, Claude Opus 5)

**Prompt intent:** Implement `src/pipeline/validate.py` — the five checks from the validation contract in `data-model.md`, a Markdown summary written to `reports/pipeline_validation.md`, and a non-zero exit code when anything fails (T016, T016c, T020, T020a).

**AI produced:** `validate()` returning a frozen `ValidationReport` of `Check(name, passed, detail)` records, `render_report()` building the evidence artifact, `write_report()`, and 16 tests in `tests/unit/test_validation.py`.

**Accepted:** Running every check and collecting all failures instead of returning on the first one, so one run names every problem. Carrying a human-readable `detail` on each check, including the passing ones, so the report shows the actual observed minimum price rather than only "PASS". Deriving the exit code from the report rather than calling `sys.exit` inside the validator, which keeps it importable and testable and leaves the process decision to the CLI in step 7.

**Bug the tests caught:** the validator itself crashed on the exact fault it exists to detect. Against a table where `price` was `VARCHAR`, `min(price)` returned a string and the threshold comparison raised `TypeError`, so a schema fault produced a stack trace and no report instead of a named failing check. The price checks now inspect the column type first and fail with the offending type in the detail. The test that found it asserts on the reported detail, not on an exception.

**Other non-obvious decisions:** an empty table reports zero rows and fails, rather than raising on a missing table, so a load that cleaned everything away is still diagnosable. Type checks only assert on columns that are present and are lenient about width (any integer type for `year`, any float type for `price`), because the contract is about the kind of value, not DuckDB's exact choice — pinning `BIGINT` would make the suite fail on a harmless representation change.

**Verification:** `py -3 -m pytest tests/unit -q` → 114 passed (18 acquire, 46 cleaning, 14 common, 17 load, 3 shell, 16 validation). Every fixture is a hand-built table; the largest is 300,000 generated rows from `range()`, which costs milliseconds and touches no dataset.

---

## 2026-08-20 — Kaggle now issues one token, not a username and key (Cursor, Claude Opus 5)

**Prompt intent:** The user reported that Kaggle gave them only a `KAGGLE_API_TOKEN`, not the username and key the spec asked for, and asked for the code to use it.

**What the AI got wrong first:** it had told the user with unwarranted confidence that "the API token *is* both values" and to split `kaggle.json` into two variables. That was out of date. Checking the current Kaggle CLI docs showed the settings page now has "Generate New Token" producing a single token, with the pair demoted to "Legacy API Credentials". The user was right and the assistant's first answer was wrong.

**Verified before changing anything, rather than trusting the model's memory:**

- The token env var is read by the client (`authenticate()` tries an access token first, then the legacy key).
- The pinned `kaggle==1.7.4.5` predates that; the token flow ships in the 2.x line, latest `2.2.4`.
- `dataset_download_files(dataset, path=..., unzip=False)` has an identical signature in 2.x, so bumping the pin does not change our call. This was the actual risk in the version bump and was checked in the 2.x source rather than assumed.

**Change:** `has_kaggle_credentials()` accepts `KAGGLE_API_TOKEN` or the legacy pair; the pin moved to `kaggle==2.2.4`; Compose passes the new variable through; `.env.example`, README, `spec.md`, and `research.md` now lead with the token and describe the pair as legacy. Both user-facing messages were reworded, since telling someone to set two variables Kaggle no longer issues is a dead end.

**Tests:** token-alone counts as credentials, blank and whitespace tokens do not, the legacy pair still counts, and a token-only environment reaches the download branch instead of the "fill data/raw/" error. 118 passed. Note the limit of this coverage: the tests mock the downloader, so they prove the *decision* is right and cannot prove the real client accepts the token. That is verified in step 7 by the actual download.

---

## 2026-08-20 — Phase 1 step 7: the real run in Docker (Cursor, Claude Opus 5)

**Prompt intent:** Wire the CLI entry point, run the pipeline on the actual dataset in Docker, and update the docs (T021, T022, T022a).

**AI produced:** `src/pipeline/runner.py` orchestrating acquire → load → validate with every stage injectable, `__main__.py` reduced to a `SystemExit(main())`, and 11 tests in `tests/unit/test_runner.py`. The Phase 0 pipeline stub and its test were deleted rather than left to rot.

**Accepted:** three exit codes instead of a pass/fail bit — `0` valid, `1` loaded but a check failed, `2` no dataset — because Compose and a grader can distinguish "your data is bad" from "I found no data". Writing the report even when validation fails, since that is the only record of what went wrong.

**The 403 investigation, which the AI initially misdiagnosed:** the first real run failed with `403 Forbidden` on the download. The AI's first hypothesis was a bad or truncated token, and it proposed falling back to a manual download. The user chose to investigate instead, which was the right call. Isolating the variables — an authenticated non-download call (`datasets list --mine`) succeeded, and file listing on an unrelated public dataset (`uciml/iris`) succeeded, so authentication was never broken — pointed at the dataset itself. A search revealed the real API identifier is `austinreese/craigslist-carstrucks-data`; the assignment's URL, `austinreese/craigslist-vehicles`, is the web page slug, and Kaggle answers an unknown slug with 403 rather than 404. Had the AI's advice been followed, the manual download would have "fixed" it while leaving the wrong constant in the code, and the API path would have stayed broken for every grader.

**What no test could have caught:** the correct slug is only knowable from the live API, and the acquisition tests mock the downloader by design. The constant now carries a comment explaining why the URL and the API identifier differ.

**Threshold verification promised in an earlier session and paid off here:** all 53 raw rows above the price ceiling were inspected. Every one is garbage — 1,111,111, 1,234,567, and values up to 3,736,928,711 — so the 1,000,000 ceiling stays. Rows without an `id` came out at exactly zero, settling the deduplication argument with evidence.

**A reporting discrepancy the AI chased down rather than rounding over:** the raw scan found 53 rows above the ceiling but the report said 48. Rather than assume, a second query confirmed 5 of them were already dropped for a missing `year` or `manufacturer`, since rules apply in order. Both numbers are right for what they measure, and the report now says so in one sentence.

**Verification:** `docker compose run --rm pipeline` → 426,880 read in 5 chunks, 377,748 loaded, all five checks PASS, exit 0. A second run skipped the download, reused the local zip, and produced 377,748 again rather than 755,496, which is the evidence that the table is replaced and not appended. 128 unit tests pass.

**Still open:** the screenshot of the validation output has to come from the user; the AI's earlier attempt at automated UI capture in Phase 0 produced a misleading image and was discarded.

---

## 2026-08-20 — User reviewed the 48 ceiling drops to keep the rule (Cursor, Grok 4.6)

**Prompt intent:** After listing the 48 cars dropped for `price > 1,000,000`, the user said they had checked them because they wanted to reinforce the decision to set that rule, and asked that this be mentioned.

**Recorded:** The row-level review was a human check of the rule, not an AI guess. Spec, data-model, and change-plan now state that the user inspected those 48 listings and confirmed none was a plausible asking price, so `MAX_PRICE = 1,000,000` stands.

**Accepted:** Document the review in SDD artifacts. No code change: the threshold was already verified by counts; this adds the user's confirmation of the actual cars.

---

## 2026-08-20 — Phase 2 start: freeze five analyses, implement collector tipping age (Cursor, Grok 4.6)

**Prompt intent:** Start Phase 2 with the five frozen questions, first analysis only (collector tipping age).

**Originality check (T025):** Kaggle page and typical notebooks already cover price-vs-year (including vintage spikes), odometer-vs-price, manufacturer counts, raw 4WD premium, and raw state maps. The five frozen questions are the tightened versions of the user's ideas. A global U-curve and cylinders-in-sports-cars were rejected.

**AI produced:** spec/research freeze of the five; `src/analysis/tipping_age.py` with SQL that keeps a trough only when an older year is more expensive; 6 unit tests on a tiny DuckDB.

**Accepted:** Interior-trough rule so a brand that only gets cheaper with age is not called a collector. Production floors: 25 listings per manufacturer-year, 10 years of data. Chart marks the trough. Analysis CLI still a stub until analyses 2–5 exist.

**Verification:** 8 unit tests on tiny DuckDB. Against the real warehouse the first SQL called Cadillac/VW/Mitsubishi 2021–22 collectors (median $200–$900). Tightened to both arms of the U plus age ≥ 15; those brands dropped. Remaining KPI on real data: 20 brands, earliest Ford 1985, latest Porsche 2005.

---

## 2026-08-20 — Phase 2 analysis 2: price-per-mile by drivetrain (Cursor, Grok 4.6)

**Prompt intent:** Implement analysis 2 as specified: dollars-per-mile by 4WD vs FWD across mileage buckets, KPI in the high-mileage bracket, grouped box plot.

**AI produced:** `src/analysis/price_per_mile.py` with SQL that drops null/zero/over-500,000 odometers, maps `awd` into 4WD, buckets mileage, and returns median dollars-per-mile at 150k+. Grouped box plot with a log y-axis and outliers hidden so the boxes are readable. 7 new unit tests.

**Accepted:** High-mileage KPI is 150k+. Odometer above 500,000 treated as erroneous for this analysis only (the pipeline left odometer uncapped). Chart is bucket × drivetrain, not a raw price bar.

**Verification:** 16 tests in `test_analyses.py`. Real warehouse: at 150k+ miles, 4WD $0.047/mi (n=25,452) vs FWD $0.025/mi (n=15,495), 4WD +88.5% vs FWD. No 2021-style junk trough this time.

---

## 2026-08-20 — Phase 2 analysis 3: F-150 state premium (Cursor, Grok 4.6)

**Prompt intent:** Confirm the State Model Premium write-up for analysis 3 and implement it.

**Accepted as written, with the control already frozen:** year × mileage buckets in SQL, not a regression; F-150 name normalized so `f-150`, `f150`, and `f 150` match; 30 listings per state.

**AI produced:** `src/analysis/state_premium.py` and tests including one that a mix of new CA trucks and old TX trucks does *not* create a fake CA premium.

**Verification:** 23 tests. Real warehouse KPI: Utah +12.8% (n=57), Maryland −13.9% (n=88). Mountain/west states sit above the controlled national median; several Great Lakes and Mid-Atlantic states sit below. That is not “California is expensive because it lists different cars.”

---

## 2026-08-20 — Phase 2 analysis 4: dealer vs owner price gap (Cursor, Grok 4.6)

**Prompt intent:** Confirm the Dealer vs. Owner write-up and implement it.

**Accepted:** Seller from `/ctd/` vs `/cto/` in the URL; missing condition kept; KPI is the average percent gap at condition levels that have both sides. Did not pair every model: that would empty most cells. Condition is the control the question named.

**Verification:** 30 tests. Real warehouse: +103.3% average dealer tax, but that average is not uniform — excellent +30.6%, fair +29.6%, good +372.5%, like new −0.8%, missing +188.1%, new 0.0%. Salvage had owners only, so it is excluded from the tax. The leftover gap at excellent/fair is the interesting dealer tax; the huge “good” and “missing” gaps still mix different inventory inside a vague label.

---

## 2026-08-20 — Dealer-tax explanation: the gap is not uniform (Cursor, Grok 4.6)

**Prompt intent:** Add the user's written interpretation of analysis 4: dealer tax is not uniform; vague labels (Good, Missing) distort the average.

**Accepted:** That paragraph is now the analysis 4 verbal explanation (and a spec note). The KPI table is still computed from SQL. One wording clash left as the user wrote it: the prose says Good and Missing are both "over 300%"; the query has Good +372.5% and Missing +188.1%.

---

## 2026-08-20 — Phase 2 analysis 5: title-condition mismatch (Cursor, Grok 4.6)

**Prompt intent:** Confirm the mismatch write-up and implement it.

**Accepted:** KPI is salvage/rebuilt share among excellent and like-new listings. Chart is a title × condition count heatmap, not a salvage-price scatter (already rejected as unreadable).

**Verification:** 37 tests. Real warehouse: 4.12% (4,547 of 110,443 premium listings). Subaru 8.7% and Honda 8.5% are the highest manufacturer rates with enough sample. Salvage listed as excellent: 833 rows; rebuilt as excellent: 2,732.

---

## 2026-08-20 — Phase 2 report writer and Streamlit tab (Cursor, Grok 4.6)

**Prompt intent:** Finish US2 presentation: auto Markdown report, five charts, analysis Compose service, Original Analysis tab.

**Accepted:** `src/analysis/report.py` calls the five existing modules (no new SQL). Each section is heading + SQL + KPI + chart + explanation. Missing DuckDB exits 2 with the same pipeline-not-run message. Streamlit reads the generated file and renders local PNGs; it does not re-query DuckDB. Chart is still a heatmap for analysis 5.

**Verification:** unit suite green, including T024 five-heading test. `docker compose run --rm analysis` on the real warehouse wrote `reports/original_analysis.md` and five PNGs in ~25s (KPIs match the frozen analyses: 20 collector brands, 4WD +88.5% vs FWD, UT/MD F-150 premium, +103.3% dealer tax, 4.12% title mismatch).

---

## 2026-08-20 — Compact SQL and charts in the analysis tab (Cursor, Grok 4.6)

**Prompt intent:** Reduce the size of the SQL blocks and images in the report/UI.

**Accepted:** SQL stays in the Markdown (assignment requires it) but is collapsed behind a details/expander. Charts are smaller PNGs (7.2×4 in at 90 dpi) and Streamlit shows them at 560px instead of full width.

---

## 2026-08-20 — Numbered left-aligned report; Porsche on trough chart (Cursor, Grok 4.6)

**Prompt intent:** Left-align the analysis tab, number the five analyses, and show Porsche on analysis 1's chart.

**Accepted:** Streamlit no longer centers the report in columns. Headings are `1.`–`5.`. The trough chart always includes the latest KPI brand (Porsche), not only the eight earliest troughs.

---

## 2026-08-20 — Analysis 1 SQL intro and explanation copy (Cursor, Grok 4.6)

**Prompt intent:** Put a prose sentence under Analysis 1's SQL heading, and use the collector-asset sentence as the explanation.

**Accepted:** SQL heading shows the DuckDB median-price/trough description; the raw query stays collapsed. Explanation is the user-authored collector-asset paragraph. Brand/year numbers stay in the KPI line.

---

## 2026-08-20 — Analysis 1 explanation: facts then collector-asset paragraph (Cursor, Grok 4.6)

**Prompt intent:** Keep the trough facts (20 brands, Ford 1985, Porsche 2005) in the explanation, then the collector-asset sentence.

**Accepted:** Explanation is the generated stats paragraph plus a blank line plus the user-authored collector-asset write-up.

---

## 2026-08-20 — Analysis 2 SQL intro, numeric summary, explanation (Cursor, Grok 4.6)

**Prompt intent:** User-authored copy for analysis 2: drivetrain definitions under SQL, 150k+ summary under numeric result, value-retention paragraph under explanation.

**Accepted:** SQL intro and explanation are the user's text. Numeric lines are still computed from DuckDB (4WD/RWD/FWD order, rank notes, 4WD vs FWD delta).

---

## 2026-08-20 — Analysis 3 SQL intro (Cursor, Grok 4.6)

**Prompt intent:** Add a prose sentence under Analysis 3's SQL heading describing the F-150 state-premium query.

**Accepted:** That sentence is the SQL intro; the raw query stays collapsed.

---

## 2026-08-20 — Analysis 4 SQL intro (Cursor, Grok 4.6)

**Prompt intent:** Add a prose sentence under Analysis 4's SQL heading.

**Accepted:** That sentence is the SQL intro; the dealer/owner query stays collapsed.

---

## 2026-08-20 — Analysis 5 SQL intro (Cursor, Grok 4.6)

**Prompt intent:** Add a prose sentence under Analysis 5's SQL heading.

**Accepted:** That sentence is the SQL intro (legal title vs seller condition); the query stays collapsed.

---

## 2026-08-20 — Analysis 5 explanation copy (Cursor, Grok 4.6)

**Prompt intent:** Replace analysis 5's explanation with the user's cross-tabulation / KPI paragraph.

**Accepted:** That wording is the explanation. The 4.12% / Subaru figures are still filled from the query so they stay in sync with the warehouse.

---

## 2026-08-20 — Streamlit Data Pipeline tab shows validation report (Cursor, Grok 4.6)

**Prompt intent:** The Data Pipeline tab was still a Phase 0 stub; wire it like the analysis tab.

**Accepted:** Tab reads `reports/pipeline_validation.md`. Missing file → run-pipeline message. PASS/FAIL banner from the report's Result line. FR-007 pipeline status is now visible in the UI.

---

## 2026-08-20 — Acquisition section copy on the Data Pipeline tab (Cursor, Grok 4.6)

**Prompt intent:** Spell out that a local zip was used, that the Kaggle API is the fallback, and that five chunks are for memory.

**Accepted:** Validation report Acquisition block uses that wording. Next pipeline run will write the same shape. Existing `pipeline_validation.md` was updated so the UI shows it without a full reload.

---

## 2026-08-20 — Pipeline report: Data Cleaning & Filtering Process (Cursor, Grok 4.6)

**Prompt intent:** Rename the Rows heading and add the sequential-cleaning intro paragraph.

**Accepted:** Heading is "Data Cleaning & Filtering Process". The intro uses the live read/loaded counts. "analysiS" corrected to "analysis".

---

## 2026-08-20 — Pipeline report: Database Loading section (Cursor, Grok 4.6)

**Prompt intent:** Add a Database Loading heading before Checks, covering DuckDB path, in-process load, and why DuckDB.

**Accepted:** That section sits between cleaning and Checks. Row count is the live loaded count.

---

## 2026-08-20 — Pipeline report: Post-Load Validation heading (Cursor, Grok 4.6)

**Prompt intent:** Replace Checks with Post-Load Validation & Integrity Checks plus an intro paragraph.

**Accepted:** New heading and copy sit after Database Loading, before the check results table.

---

## 2026-08-20 — Pipeline report: dollar signs on price ceiling (Cursor, Grok 4.6)

**Prompt intent:** Show `$` next to the 1,000,000 values in the price ceiling check detail.

**Accepted:** Detail is now `maximum price $… (must be <= $1,000,000)`.

---

## 2026-08-21 — Pipeline report: whole-dollar ceiling format (Cursor, Grok 4.6)

**Prompt intent:** Fix `maximum price $1,000,000.00 (must be ≤ $1,000,000)` looking inconsistent.

**Accepted:** Whole-dollar amounts omit `.00`, so both sides read `$1,000,000`.

---

## 2026-08-21 — Pipeline report: escape currency $ for Streamlit (Cursor, Grok 4.6)

**Prompt intent:** Fix `maximum price $1,000,000 (must be ≤ $1,000,000)` which Streamlit renders as KaTeX.

**Accepted:** Markdown report escapes `$` as `\$` so both amounts display as currency.

---

## 2026-08-21 — Pipeline report: validation passed quality stamp (Cursor, Grok 4.6)

**Prompt intent:** Add a blockquote under the green Validation passed banner.

**Accepted:** On PASS, the report starts with that quality-stamp quote so it renders directly under the Streamlit success banner.

---

## 2026-08-21 — Component 3 Generate Insights (Cursor, Grok 4.6)

**Prompt intent:** Start Phase 3 / US3: button → aggregates → gpt-4o-mini → trend, anomaly, correlation, with three error messages.

**Accepted:** Payload contract aligned with the five frozen analyses (not the old candidate groups). Tests mock OpenAI. Timeout 30s. Streamlit renders bullets or `MISSING_API_KEY` / `NETWORK_ERROR` / `INVALID_RESPONSE`.

---

## 2026-08-21 — Insights: catch OpenAI 429 quota traceback (Cursor, Grok 4.6)

**Prompt intent:** Clicking Generate Insights showed `openai.RateLimitError` 429 insufficient_quota as a Streamlit traceback.

**Accepted:** Map quota/rate-limit to `QUOTA_EXCEEDED` and other API status errors to `API_ERROR`. No traceback in the UI.

---

## 2026-08-21 — Insights: 429 retried into a fake network error (Cursor, Grok 4.6)

**Prompt intent:** After the quota traceback fix, the UI showed "Could not reach the OpenAI API."

**Accepted:** Docker can reach `api.openai.com` (401 without a key). The SDK was retrying 429 until the 30s timeout. `max_retries=0` so quota shows as quota.

---

## 2026-08-21 — Phase 4 Docker polish (Cursor, Grok 4.6)

**Prompt intent:** Is the Docker rubric finished (compose-only, three services, .env.example, network/volume, run order, pinned 3.11, Windows README)?

**Accepted:** Explicit `used-cars` network; shared `./data` and `./reports` bind mounts (host-visible, not a named volume); no `depends_on` (documented); images `python:3.11-slim-bookworm`; README clean-machine path for Windows and Unix.

---

## 2026-08-21 — Insights cache for quota-free demo (Cursor, Grok 4.6)

**Prompt intent:** Phase 3 rubric check; optional cache last insights so graders can demo without burning quota.

**Accepted:** Successful results are stored in `reports/last_insights.json` with no API key. Missing-key and other errors still show a clear message.

---

## 2026-08-20 — Pipeline report: dollar sign on price floor (Cursor, Grok 4.6)

**Prompt intent:** Show `$` next to the observed minimum price in the floor check detail.

**Accepted:** Detail is now `minimum price $… (must be > 0)`.

---

## 2026-08-21 — Close Phase 3 insights (Cursor, Grok 4.6)

**Prompt intent:** Finish Phase 3: screenshots and `feat: insights` then `test: insights`.

**Accepted:** `screenshots/insights.png` (cached trend/anomaly/correlation) and `screenshots/insights-missing-key.png` (clear missing-key message). Compose `OPENAI_API_KEY` restored to `${OPENAI_API_KEY:-}` after the missing-key capture.

---

## 2026-08-21 — Include parts-only in title mismatch (Cursor, Grok 4.6)

**Prompt intent:** Include `parts only` titles listed as excellent/like-new in Analysis 5 calculations.

**Accepted:** `PROBLEM_TITLES` is now salvage, rebuilt, and parts only. Spec/research/change-plan updated. Unit test added.

---

## 2026-08-23 — Add new to title-mismatch premium set (Cursor, Grok 4.6)

**Prompt intent:** Include `new` with excellent/like-new in the Analysis 5 KPI.

**Accepted:** `PREMIUM_CONDITIONS` is excellent, new, like new. `good` and `fair` stay out.

---

## 2026-08-23 — Phase 4 Docker polish (Cursor, Grok 4.6)

**Prompt intent:** Start Phase 4 — Docker as a first-class deliverable.

**Accepted:** Restored the Insights Streamlit UI from git (working copy had been stubbed). Kept documented run order instead of `depends_on`. README notes `127.0.0.1:8501` on Windows. T043/T045 marked done.

---

## 2026-08-23 — Phase 5 polish and evidence (Cursor, Grok 4.6)

**Prompt intent:** Continue to assignment Phase 5 (Slice E leftover + US2 evidence): tests, screenshots, AI-log audit, spec converge.

**AI produced:** Confirmed T024 already existed (`tests/unit/test_report.py`, 10 tests). Host `pytest tests/unit` → 196 passed. Captured Streamlit presentation screenshots (`step1.1`–`step1.2`, `step2.1`–`step2.6`, `step5.1`–`step5.2`) and copied the five generated chart PNGs into `screenshots/`. Rewrote `analyze-report.md`; aligned plan/spec/quickstart/change-plan drift (frozen analyses, `127.0.0.1`, assignment Phase 5 = tasks.md Phase 6).

**Accepted:** Screenshot pack and the spec-kit drift fixes. T024/T033/T044/T046/T047 marked done.

**Changed by hand / project constraints:** Did not commit (user did not ask). Did not add `depends_on`. Did not fold `good`/`fair` into the Analysis 5 KPI.

**Verification:** App on http://127.0.0.1:8501 shows validation 377,748, five analyses including Analysis 5 4.14% (4,613 of 111,447), and cached trend/anomaly/correlation. Unit suite 196 passed.

---

## 2026-08-23 — Drop Phase 0 shell screenshots (Cursor, Grok 4.6)

**Prompt intent:** Remove `step0.1`–`step0.3` from the README table; they were empty-shell shots and not needed.

**Accepted:** Deleted the three PNGs, dropped those README rows, marked change-plan Slice D complete, and cleared the stale “uncommitted” next-change note.

---

## 2026-08-24 — Switch Generate Insights to Gemini (Cursor, Grok 4.6)

**Prompt intent:** Switch Insights from OpenAI `gpt-4o-mini` to the Gemini API so a live Generate Insights call can be tried after the OpenAI project ran out of credit.

**AI produced:** Replaced `openai` with `google-genai==1.28.0`. Client uses `gemini-2.0-flash`, 30s timeout, and SDK retry `attempts=1` (no retries). Env `GEMINI_API_KEY` (alt `GOOGLE_API_KEY`). Same aggregates-only payload, JSON parser, three error cases plus quota/API messages, and `reports/last_insights.json` cache. Spec/constitution 1.1.0, README, Compose, and Streamlit copy updated.

**Accepted:** Gemini `gemini-2.0-flash` via Google AI Studio. Tests stay mocked.

**Changed by hand / project constraints:** Historical error screenshots still show OpenAI copy; README notes that. Did not commit.

**Verification:** Host `pytest tests/unit` → 196 passed. Live Gemini call still needs `GEMINI_API_KEY` in `.env` and a rebuilt `app` image.

---

## 2026-08-24 — Gemini 404 on retired flash model (Cursor, Grok 4.6)

**Prompt intent:** Generate Insights showed “The Gemini API returned an error. Check your key and plan, then try again.”

**AI produced:** Probed the live key in the `app` container (key present, 53 chars). The call failed with `404 NOT_FOUND`: `models/gemini-2.0-flash is no longer available; use models/gemini-3.6-flash`. Confirmed `gemini-3.6-flash` returns JSON. Switched `MODEL` and living spec/README/constitution 1.1.1.

**Accepted:** Pin `gemini-3.6-flash` (Google’s replacement). Key was not the problem.

**Changed by hand / project constraints:** Did not commit. Probe script deleted.

**Verification:** Probe `SUCCESS {"ok": true}` against `gemini-3.6-flash`. Unit tests after the model pin.

---

## 2026-08-24 — Insight bullets rendered as LaTeX (Cursor, Grok 4.6)

**Prompt intent:** Cached insights showed mashed italic text (e.g. `$3,400 across` looking like `3, 400across`).

**AI produced:** Streamlit markdown treats `$…$` as math. Escaped model copy in `src/insights/display.py` before `st.markdown`. Unit tests for dollar amounts. Restored a broken Component 1 subheader quote.

**Accepted:** Escape `$` (and `* _ \ ``) in titles/explanations. Cache JSON was already correctly spaced.

**Changed by hand / project constraints:** Did not regenerate insights (cache reused). Did not commit.

**Verification:** Unit tests for display helper; Insights tab after container restart.

---

## 2026-08-24 — Three named Gemini HTTP errors (Cursor, Grok 4.6)

**Prompt intent:** Component 3 error handling should cover 3 new Gemini errors.

**AI produced:** Mapped Gemini HTTP 400 INVALID_ARGUMENT, 403 PERMISSION_DENIED, and 404 NOT_FOUND to dedicated Streamlit messages (FR-009b). Invalid API key on 400 still uses the missing-key copy. 5xx stays the generic API error. Unit tests mock ClientError-shaped exceptions.

**Accepted:** Those three status codes as the new cases. Tests stay mocked.

**Changed by hand / project constraints:** Did not commit. Did not recapture error screenshots.

**Verification:** `pytest tests/unit/test_insights_errors.py tests/unit/test_phase0_shell.py`.

---

## 2026-08-24 — FR-009 Gemini missing key / network / invalid response (Cursor, Grok 4.6)

**Prompt intent:** Handle three Gemini errors: Missing API key, Network error, and Invalid response.

**AI produced:** Confirmed FR-009 already mapped those three. Tightened Gemini SDK mapping: blank/unset `GEMINI_API_KEY`, timeout/connect/503 → network, empty or truncated JSON → invalid response. Extra tests; 400/403/404 named messages kept.

**Accepted:** The three assignment error cases as Gemini user messages. No traceback.

**Changed by hand / project constraints:** Did not commit.

**Verification:** `pytest tests/unit/test_insights_errors.py`.

---

## 2026-08-24 — Simulate Insights network error (Cursor, Grok 4.6)

**Prompt intent:** User raised `InsightsNetworkError("Simulated network error")` but did not see the network message.

**AI produced:** Removed the hardcoded raise. Explained Docker does not mount `src/`, the UI uses the fixed `NETWORK_ERROR` copy (not the exception string), and cached bullets still show. Added `UC_SIMULATE_INSIGHTS_ERROR` (`network` / `missing` / `invalid`).

**Accepted:** Env-var simulation instead of a permanent raise.

**Changed by hand / project constraints:** Did not write the user's `.env`. Did not commit.

**Verification:** Unit tests for the simulate env var.

---

## 2026-08-25 — Gemini Insights errors demonstrated (Cursor, Grok 4.6)

**Prompt intent:** Write that the user managed to get the errors for the Gemini model.

**AI produced:** README status and screenshot notes, change-plan drift, and this log line.

**Accepted:** Live Gemini Insights error handling was demonstrated in the UI: missing API key and invalid response.

**Changed by hand / project constraints:** Network error was simulated via `UC_SIMULATE_INSIGHTS_ERROR`; the user confirmed missing-key and invalid-response. Did not commit.

**Verification:** User reported missing-key success; invalid-response simulation runs in the rebuilt `app` container.

---

## 2026-08-25 — Four Gemini error screenshots (Cursor, Grok 4.6)

**Prompt intent:** Upload all four error screenshots to `screenshots/` and note that all four Gemini errors were handled.

**AI produced:** Copied PNGs as `gemini-missing-api-key.png`, `gemini-network-error.png`, `gemini-invalid-response.png`, `gemini-api-error.png`. Updated README (EN/HE) status and table, change-plan, and this log.

**Accepted:** All four live Gemini errors were handled: missing API key, network, invalid response, and generic API error.

**Changed by hand / project constraints:** Did not commit.

**Verification:** Four files present under `screenshots/gemini-*.png`.

---

For every later AI session, append:

1. Date and tool  
2. What you asked for  
3. What the model wrote  
4. What you kept  
5. What you rejected or rewrote yourself  
