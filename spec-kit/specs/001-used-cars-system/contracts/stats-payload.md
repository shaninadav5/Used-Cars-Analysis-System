# Stats payload contract (insights)

The Streamlit **Generate Insights** action MUST send a JSON object like the schema below to OpenAI `gpt-4o-mini`. It MUST NOT include raw listing rows or API keys.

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
  "by_manufacturer_price_per_10k_miles": [
    {"manufacturer": "string", "median_price_per_10k_miles": 0, "n": 0}
  ],
  "fuel_premium_by_region": [
    {"census_region": "string", "fuel": "string", "median_price": 0, "n": 0}
  ],
  "transmission_gap_controlled": [
    {"age_bucket": "string", "odo_bucket": "string", "transmission": "string", "median_price": 0, "n": 0}
  ],
  "title_condition_mismatch": [
    {"manufacturer": "string", "mismatch_rate": 0, "n": 0}
  ],
  "drivetrain_climate_gap": [
    {"climate_band": "snow|sun", "drive": "string", "median_price": 0, "n": 0}
  ]
}
```

Lists SHOULD be capped (e.g. top 15 groups) to keep the prompt small.

## Expected model output

The prompt MUST request JSON:

```json
{
  "insights": [
    {"type": "trend", "title": "string", "explanation": "string"},
    {"type": "anomaly", "title": "string", "explanation": "string"},
    {"type": "correlation", "title": "string", "explanation": "string"}
  ]
}
```

A successful response MUST contain at least one of each `type`. Missing keys, non-JSON, or empty content MUST map to the invalid-response user message.
