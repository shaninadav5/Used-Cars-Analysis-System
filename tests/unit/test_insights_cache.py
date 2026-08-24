"""Cache of the last successful insights. No Gemini, no API key."""

from src.insights.cache import load_insights, save_insights
from src.insights.parse import Insight


def sample_insights():
    return (
        Insight("trend", "T", "Trend explanation."),
        Insight("anomaly", "A", "Anomaly explanation."),
        Insight("correlation", "C", "Correlation explanation."),
    )


def test_cache_round_trip_does_not_store_an_api_key(tmp_path):
    path = tmp_path / "last_insights.json"

    saved = save_insights(sample_insights(), path)
    loaded = load_insights(saved)

    assert loaded == sample_insights()
    text = path.read_text(encoding="utf-8")
    assert "sk-" not in text
    assert "OPENAI_API_KEY" not in text
    assert "GEMINI_API_KEY" not in text
    assert "api_key" not in text


def test_missing_or_corrupt_cache_returns_none(tmp_path):
    missing = tmp_path / "nope.json"
    bad = tmp_path / "bad.json"
    bad.write_text("{", encoding="utf-8")

    assert load_insights(missing) is None
    assert load_insights(bad) is None
