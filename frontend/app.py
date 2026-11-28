from pathlib import Path

import streamlit as st

from frontend.components.dashboard import (
    render_dataset_period,
    render_kpi_cards,
    render_recent_telemetry,
    render_risk_distribution,
)
from frontend.components.chat import render_chat_interface
from frontend.services.api_client import APIError, get_dashboard_metrics


st.set_page_config(
    page_title="ColdChain-AI | Operations Intelligence",
    page_icon="❄️",
    layout="wide",
    initial_sidebar_state="expanded",
)


def load_custom_css() -> None:
    """Load the application stylesheet."""
    css_path = Path(__file__).parent / "styles" / "main.css"

    if css_path.exists():
        css = css_path.read_text(encoding="utf-8")
        st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def render_header() -> None:
    """Render the application header."""
    st.markdown(
        """
        <div class="cc-brand">ColdChain-AI · Intelligence Platform</div>
        <div class="cc-title">Cold Chain Operations</div>
        <div class="cc-subtitle">
            Supply chain visibility, risk intelligence and evidence-grounded AI assistance
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar() -> None:
    """Render sidebar branding and data information."""
    with st.sidebar:
        st.markdown("## ❄️ ColdChain-AI")
        st.caption("Operations Intelligence Platform")

        st.divider()

        st.markdown("**Platform modules**")
        st.markdown("- Operations overview")
        st.markdown("- AI operations assistant")
        st.markdown("- Evidence and rule intelligence")

        st.divider()

        st.markdown("**Data coverage**")
        st.caption("Historical telemetry: January 2021 – August 2024")
        st.caption("Dashboard metrics are retrieved from the SQL Server database.")

        st.divider()

        st.caption("Backend: FastAPI · LangGraph · MCP")
        st.caption("Frontend: Streamlit · Plotly")


def render_operations_dashboard() -> None:
    """Fetch and render SQL-backed operational metrics."""
    header_col, refresh_col = st.columns([5, 1])

    with header_col:
        st.subheader("Operations overview")
        st.caption(
            "Dataset-level indicators and the latest available telemetry records."
        )

    with refresh_col:
        if st.button("↻ Refresh", width="stretch"):
            st.rerun()

    try:
        dashboard_data = get_dashboard_metrics()

    except APIError as exc:
        st.error(str(exc))
        st.info(
            "Make sure the FastAPI backend is running at "
            "`http://127.0.0.1:8000` and try refreshing."
        )
        return

    summary = dashboard_data.get("summary", {})
    risk_distribution = dashboard_data.get("risk_distribution", [])
    recent_records = dashboard_data.get("recent_records", [])

    render_kpi_cards(summary)

    st.divider()

    chart_col, period_col = st.columns([3, 2])

    with chart_col:
        st.markdown("#### Risk classification")
        render_risk_distribution(risk_distribution)

    with period_col:
        st.markdown("#### Dataset coverage")
        render_dataset_period(summary)

        st.markdown("#### Data source")
        st.caption("SQL Server · agent_views.vw_telemetry_overview")
        st.caption(
            f"Showing the latest {len(recent_records)} records returned by the API."
        )

    st.divider()

    st.markdown("#### Recent telemetry")
    st.caption(
        "These are the latest records in the historical dataset, "
        "not live tracking updates."
    )

    render_recent_telemetry(recent_records)


def main() -> None:
    load_custom_css()
    render_sidebar()
    render_header()

    st.write("")

    operations_tab, assistant_tab = st.tabs(
        ["◈ Operations overview", "✧ AI assistant"]
    )

    with operations_tab:
        render_operations_dashboard()

    with assistant_tab:
        st.subheader("AI operations assistant")
        st.caption(
            "Ask questions about telemetry, cold-chain rules, "
            "SOP evidence and operational risk."
        )
        render_chat_interface()

    st.markdown(
        """
        <div class="cc-footer">
            ColdChain-AI · Historical telemetry dataset (2021–2024)
            · SQL-backed metrics · MCP-powered AI
        </div>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()