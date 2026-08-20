from dotenv import load_dotenv

load_dotenv()

from pathlib import Path
import os

import duckdb
import streamlit as st

from src.analysis.report import ImageBlock, MarkdownBlock, SqlBlock, iter_report_blocks
from src.common.messages import (
    ANALYSIS_NOT_RUN,
    API_ERROR,
    PIPELINE_NOT_RUN,
    VALIDATION_NOT_RUN,
)
from src.common.paths import (
    analysis_report_path,
    duckdb_path,
    reports_dir,
    validation_report_path,
)
from src.insights.cache import load_insights, save_insights
from src.insights.generate import generate_insights
from src.insights.parse import Insight

st.set_page_config(page_title="Used Cars Analysis", layout="wide")
st.title("Used Cars Analysis System")
st.caption(
    "Three Dockerized components. Run `pipeline`, then `analysis`, then open this UI. "
    "Generate Insights sends aggregates to gpt-4o-mini — never raw listings."
)

pipeline_tab, analysis_tab, insights_tab = st.tabs(
    ["Data Pipeline", "Original Analysis", "AI Insights"]
)


CHART_DISPLAY_WIDTH = 560


def show_pipeline_report() -> None:
    """Render the pipeline validation Markdown written by the pipeline service."""
    report = validation_report_path()
    if not report.is_file():
        st.warning(VALIDATION_NOT_RUN)
        st.markdown(
            """
            ```powershell
            docker compose run --rm pipeline
            ```

            Then refresh this tab.
            """
        )
        return

    text = report.read_text(encoding="utf-8")
    if "**Result:** PASS" in text:
        st.success("Validation passed.")
    elif "**Result:** FAIL" in text:
        st.error("Validation failed. See the checks below.")
    st.markdown(text)


def show_analysis_report() -> None:
    """Render the generated Markdown report, with charts as local images."""
    report = analysis_report_path()
    if not report.is_file():
        st.warning(ANALYSIS_NOT_RUN)
        st.markdown(
            """
            After the pipeline has loaded DuckDB:

            ```powershell
            docker compose run --rm analysis
            ```

            Then refresh this tab.
            """
        )
        return

    markdown = report.read_text(encoding="utf-8")
    st.markdown(
        """
        <style>
        div[data-testid="stImage"] { text-align: left; }
        div[data-testid="stImage"] img { margin-left: 0 !important; }
        </style>
        """,
        unsafe_allow_html=True,
    )
    for block in iter_report_blocks(markdown, reports_dir()):
        if isinstance(block, MarkdownBlock):
            if block.text.strip():
                st.markdown(block.text)
        elif isinstance(block, SqlBlock):
            with st.expander("Show SQL query", expanded=False):
                st.code(block.sql, language="sql")
        elif isinstance(block, ImageBlock):
            path: Path = block.path
            if path.is_file():
                st.image(str(path), caption=block.alt, width=CHART_DISPLAY_WIDTH)
            else:
                st.warning(f"Chart not found: `{path.name}`")


def _render_insight_bullets(insights: tuple[Insight, ...]) -> None:
    for insight in insights:
        st.markdown(
            f"- **{insight.type.title()} — {insight.title}.** {insight.explanation}"
        )


def show_insights() -> None:
    """Send aggregated stats to gpt-4o-mini and render trend/anomaly/correlation."""
    st.write(
        "The button sends **aggregated statistics** from the five original analyses "
        "to OpenAI `gpt-4o-mini` (not raw listings). Expect a trend, an anomaly, "
        "and a correlation. Set `OPENAI_API_KEY` in `.env` and restart the app. "
        "The last successful result is cached under `reports/last_insights.json` "
        "so a demo does not need a second paid call."
    )
    cached = load_insights()
    clicked = st.button("Generate Insights", type="primary")

    if clicked:
        warehouse = duckdb_path()
        if not warehouse.is_file():
            st.warning(PIPELINE_NOT_RUN)
        else:
            with st.spinner("Asking gpt-4o-mini…"):
                try:
                    with duckdb.connect(str(warehouse), read_only=True) as connection:
                        result = generate_insights(
                            connection, api_key=os.environ.get("OPENAI_API_KEY")
                        )
                except Exception:
                    st.error(API_ERROR)
                    result = None
            if result is not None:
                if result.error:
                    st.error(result.error)
                else:
                    save_insights(result.insights)
                    cached = result.insights

    if cached:
        st.caption("Last generated insights (cached). Click the button to refresh.")
        _render_insight_bullets(cached)


with pipeline_tab:
    st.subheader("Component 1 — Download, clean, load")
    show_pipeline_report()

with analysis_tab:
    st.subheader("Component 2 — Five original analyses")
    show_analysis_report()

with insights_tab:
    st.subheader("Component 3 — Generate insights")
    show_insights()
