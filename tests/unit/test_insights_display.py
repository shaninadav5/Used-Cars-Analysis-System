"""Insight bullets must not let dollar amounts become Streamlit LaTeX."""

from src.insights.display import as_markdown_text, format_insight_bullet
from src.insights.parse import Insight


def test_dollar_amounts_are_escaped_so_they_are_not_math_delimiters():
    text = as_markdown_text(
        "Ford trough is $3,400 across 42 listings vs Audi $3,997.50."
    )

    assert r"\$3,400" in text
    assert r"\$3,997.50" in text
    assert " across 42 listings vs Audi " in text
    assert text.count(r"\$") == 2


def test_bullet_keeps_the_label_bold_and_escapes_the_body():
    insight = Insight(
        "trend",
        "Collector troughs",
        "Ford trough is $3,400 across 42 listings.",
    )

    markdown = format_insight_bullet(insight)

    assert markdown.startswith("- **Trend — Collector troughs.** ")
    assert r"\$3,400" in markdown
    assert " across 42 listings." in markdown
