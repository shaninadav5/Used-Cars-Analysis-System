"""Parser tests: valid JSON, fences, truncated text, missing types. No network."""

import pytest

from src.insights.parse import InvalidInsightsError, parse_insights

VALID = """
{
  "insights": [
    {"type": "trend", "title": "Older Fords rebound", "explanation": "Trough years cluster in the 1980s."},
    {"type": "anomaly", "title": "Title mismatch", "explanation": "Premium salvage share is not zero."},
    {"type": "correlation", "title": "4WD holds value", "explanation": "High-mileage 4WD dollars-per-mile exceed FWD."}
  ]
}
"""


def test_valid_json_returns_one_of_each_type():
    insights = parse_insights(VALID)

    assert [item.type for item in insights] == ["trend", "anomaly", "correlation"]
    assert insights[0].title == "Older Fords rebound"


def test_fenced_json_is_accepted():
    insights = parse_insights("```json\n" + VALID + "\n```")

    assert len(insights) == 3


def test_empty_or_truncated_json_is_invalid():
    with pytest.raises(InvalidInsightsError):
        parse_insights("")
    with pytest.raises(InvalidInsightsError):
        parse_insights("{")
    with pytest.raises(InvalidInsightsError):
        parse_insights("not json")


def test_missing_insights_key_is_invalid():
    with pytest.raises(InvalidInsightsError):
        parse_insights('{"hello": []}')


def test_missing_a_required_type_is_invalid():
    with pytest.raises(InvalidInsightsError):
        parse_insights(
            """
            {"insights": [
              {"type": "trend", "title": "A", "explanation": "B"},
              {"type": "anomaly", "title": "C", "explanation": "D"}
            ]}
            """
        )


def test_blank_title_is_invalid():
    with pytest.raises(InvalidInsightsError):
        parse_insights(
            """
            {"insights": [
              {"type": "trend", "title": " ", "explanation": "B"},
              {"type": "anomaly", "title": "C", "explanation": "D"},
              {"type": "correlation", "title": "E", "explanation": "F"}
            ]}
            """
        )
