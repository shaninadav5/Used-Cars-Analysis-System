# Stats payload contract (insights)

The Streamlit **Generate Insights** action MUST send a JSON object like the schema below to Gemini `gemini-3.6-flash`. It MUST NOT include raw listing rows, row-level chart series, SQL, API keys, or the `description` field.

The aggregates MUST come from the five frozen original analyses (research.md R5), plus a compact dataset summary, so the model comments on the same evidence the report already showed.

```json
{
  "dataset": {
    "row_count": 0,
    "price_min": 0,
    "price_median": 0,
    "price_p95": 0,
    "year_min": 0,
    "year_max": 0
  },
  "kpis": {
    "collector_trough": {"label": "string", "value": "string"},
    "price_per_mile": {"label": "string", "value": "string"},
    "f150_state_premium": {"label": "string", "value": "string"},
    "dealer_owner": {"label": "string", "value": "string"},
    "title_mismatch": {"label": "string", "value": "string"}
  },
  "collector_troughs": [
    {"manufacturer": "string", "trough_year": 0, "trough_age": 0, "trough_median": 0, "trough_n": 0}
  ],
  "price_per_mile_by_drivetrain": [
    {"drivetrain": "string", "median_dpm": 0, "n": 0}
  ],
  "f150_state_premium": [
    {"state": "string", "median_premium": 0, "n": 0}
  ],
  "dealer_owner_gap": [
    {"condition_label": "string", "dealer_median": 0, "owner_median": 0, "dealer_tax": 0, "dealer_n": 0, "owner_n": 0}
  ],
  "title_condition_mismatch": [
    {"manufacturer": "string", "premium_n": 0, "mismatch_n": 0, "mismatch_rate": 0}
  ]
}
```

Lists MUST be capped at 15 groups. `price_per_mile_by_drivetrain` is the high-mileage (150k+) median only, not the row-level box-plot series.

## Model call

- Model: `gemini-3.6-flash`
- Timeout: 30 seconds
- Retries: none (`MAX_RETRIES=0`), so a 429 quota error is not retried until it looks like a timeout
- HTTP 400 INVALID_ARGUMENT, 403 PERMISSION_DENIED, and 404 NOT_FOUND MUST map to dedicated user messages (not the generic API error)
- The prompt MUST request JSON only
- The request MUST NOT include `GEMINI_API_KEY` in the payload or logs

## Expected model output

```json
{
  "insights": [
    {"type": "trend", "title": "string", "explanation": "string"},
    {"type": "anomaly", "title": "string", "explanation": "string"},
    {"type": "correlation", "title": "string", "explanation": "string"}
  ]
}
```

A successful response MUST contain at least one of each `type`, and each item MUST have non-empty `title` and `explanation`. Missing keys, non-JSON, empty content, or truncated JSON MUST map to the invalid-response user message.

The last successful parsed insights MAY be cached under `reports/last_insights.json` (no API key) so a demo can show bullets without a second paid call.
