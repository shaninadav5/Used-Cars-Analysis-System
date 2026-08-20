"""User-facing messages. Keep copy here so unit tests can lock the wording."""

PIPELINE_STUB = (
    "Pipeline stub (Phase 0). Download, clean, DuckDB load, and validation "
    "are not implemented yet."
)

ANALYSIS_STUB = (
    "Analysis stub (Phase 0). The five original analyses and Markdown report "
    "are not implemented yet."
)

INSIGHTS_STUB = (
    "Generate Insights is not implemented yet (Phase 0). Later this button "
    "will send aggregated statistics to OpenAI gpt-4o-mini."
)

MISSING_API_KEY = (
    "OpenAI API key is missing. Copy .env.example to .env, set OPENAI_API_KEY, "
    "and restart the app."
)

NETWORK_ERROR = (
    "Could not reach the OpenAI API. Check your network connection and try again."
)

INVALID_RESPONSE = (
    "The model returned a response that could not be read. No insights were generated."
)

PIPELINE_NOT_RUN = (
    "No DuckDB warehouse found. Run the pipeline service first: "
    "docker compose run --rm pipeline"
)
