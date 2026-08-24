"""Format insight bullets for Streamlit without treating prices as LaTeX."""

from __future__ import annotations

from src.insights.parse import Insight


def as_markdown_text(text: str) -> str:
    """Escape copy so Streamlit markdown will not parse it as math or emphasis."""
    return (
        text.replace("\\", "\\\\")
        .replace("$", r"\$")
        .replace("*", r"\*")
        .replace("_", r"\_")
        .replace("`", r"\`")
    )


def format_insight_bullet(insight: Insight) -> str:
    """One markdown bullet: bold type/title, escaped explanation."""
    kind = as_markdown_text(insight.type.title())
    title = as_markdown_text(insight.title)
    explanation = as_markdown_text(insight.explanation)
    return f"- **{kind} — {title}.** {explanation}"
