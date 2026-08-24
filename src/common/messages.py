"""User-facing messages. Keep copy here so unit tests can lock the wording."""

PIPELINE_STUB = (
    "Pipeline stub (Phase 0). Download, clean, DuckDB load, and validation "
    "are not implemented yet."
)

ANALYSIS_STUB = (
    "Analysis stub (Phase 0). The five original analyses and Markdown report "
    "are not implemented yet."
)

ANALYSIS_NOT_RUN = (
    "No analysis report found. Run the analysis service first: "
    "docker compose run --rm analysis"
)

VALIDATION_NOT_RUN = (
    "No pipeline validation report found. Run the pipeline service first: "
    "docker compose run --rm pipeline"
)

INSIGHTS_STUB = (
    "Generate Insights is not implemented yet (Phase 0). Later this button "
    "will send aggregated statistics to Gemini."
)

MISSING_API_KEY = (
    "Gemini API key is missing. Copy .env.example to .env, set GEMINI_API_KEY, "
    "and restart the app."
)

NETWORK_ERROR = (
    "Could not reach the Gemini API. Check your network connection and try again."
)

INVALID_RESPONSE = (
    "The model returned a response that could not be read. No insights were generated."
)

QUOTA_EXCEEDED = (
    "The Gemini API quota was exceeded. Check your Google AI Studio plan and "
    "free-tier limits, then try again."
)

API_ERROR = (
    "The Gemini API returned an error. Check your key and plan, then try again."
)

INVALID_ARGUMENT = (
    "The Gemini API rejected the request (invalid argument). Check the API key "
    "and model, then try again."
)

PERMISSION_DENIED = (
    "Gemini denied this API key (permission denied). Restrict the key to the "
    "Gemini API in Google AI Studio or Cloud Credentials, then restart the app."
)

MODEL_NOT_FOUND = (
    "The Gemini model is not available (not found). It may have been retired. "
    "Check the model name and try again."
)

PIPELINE_NOT_RUN = (
    "No DuckDB warehouse found. Run the pipeline service first: "
    "docker compose run --rm pipeline"
)

DATASET_NOT_FOUND = (
    "No dataset available. Either download the Craigslist vehicles dataset and "
    "place the .csv or .zip in data/raw/, or set KAGGLE_API_TOKEN in .env "
    "(from https://www.kaggle.com/settings/api) so the pipeline can download it."
)

KAGGLE_CREDENTIALS_MISSING = (
    "KAGGLE_API_TOKEN is not set (nor the legacy KAGGLE_USERNAME and "
    "KAGGLE_KEY pair), so the Kaggle API was skipped."
)

KAGGLE_DOWNLOAD_FAILED = "Kaggle download failed: {reason}"

USING_LOCAL_FILE = "Using existing dataset file: {path}"

USING_KAGGLE_DOWNLOAD = "Downloaded dataset from the Kaggle API: {path}"

VALIDATION_PASSED = "Validation passed: {rows} rows loaded."

VALIDATION_FAILED = "Validation FAILED. Failing checks: {failures}"

VALIDATION_PASSED_STAMP = (
    "This is a final quality stamp determining that the database (DuckDB) is "
    "stable, clean, and completely accurate—allowing you to proceed with peace "
    "of mind to the next stage of the project (advanced analytics and AI models)."
)
