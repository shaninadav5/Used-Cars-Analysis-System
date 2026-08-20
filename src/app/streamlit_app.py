import streamlit as st

from src.common.messages import ANALYSIS_STUB, INSIGHTS_STUB, PIPELINE_STUB

st.set_page_config(page_title="Used Cars Analysis", layout="wide")
st.title("Used Cars Analysis System")
st.caption(
    "Phase 0 shell — three Dockerized components. "
    "Pipeline, original analyses, and live OpenAI insights are not implemented yet."
)

pipeline_tab, analysis_tab, insights_tab = st.tabs(
    ["Data Pipeline", "Original Analysis", "AI Insights"]
)

with pipeline_tab:
    st.subheader("Component 1 — Download, clean, load")
    st.info(PIPELINE_STUB)
    st.markdown(
        """
        Later this tab will show validation after load (row count, price range, types).

        Run order (when implemented):

        ```powershell
        docker compose run --rm pipeline
        ```
        """
    )

with analysis_tab:
    st.subheader("Component 2 — Five original analyses")
    st.info(ANALYSIS_STUB)
    st.markdown(
        """
        Later this tab will show the auto-generated Markdown report and five charts.

        ```powershell
        docker compose run --rm analysis
        ```
        """
    )

with insights_tab:
    st.subheader("Component 3 — Generate insights")
    st.write(
        "A **Generate Insights** button will send aggregated statistics to "
        "`gpt-4o-mini` and show at least three insights: trend, anomaly, correlation."
    )
    if st.button("Generate Insights", type="primary"):
        st.warning(INSIGHTS_STUB)
