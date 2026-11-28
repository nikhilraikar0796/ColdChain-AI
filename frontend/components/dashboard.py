import pandas as pd
import plotly.express as px
import streamlit as st


def render_kpi_cards(summary: dict) -> None:
    """Render the primary cold-chain monitoring KPIs."""

    st.subheader("Network overview")

    metrics = [
        ("Total telemetry records", f"{summary['total_records']:,}"),
        ("High-temperature readings", f"{summary['temperature_above_4c']:,}"),
        ("Below-freezing readings", f"{summary['temperature_below_0c']:,}"),
        (
            "Average temperature",
            f"{summary['average_temperature']:.2f} °C",
        ),
        (
            "Average delay probability",
            f"{summary['average_delay_probability']:.1%}",
        ),
    ]

    columns = st.columns(len(metrics))

    for column, (label, value) in zip(columns, metrics):
        with column:
            st.metric(label=label, value=value)


def render_risk_distribution(records: list[dict]) -> None:
    """Render the full-dataset risk classification chart."""

    st.subheader("Risk distribution")

    if not records:
        st.info("No risk distribution data is available.")
        return

    labels = [
        record["risk_classification"]
        for record in records
    ]

    values = [
        record["record_count"]
        for record in records
    ]

    figure = px.pie(
        names=labels,
        values=values,
        hole=0.62,
        title="Telemetry records by risk classification",
    )

    figure.update_traces(
        textposition="inside",
        textinfo="label+percent",
        hovertemplate=(
            "%{label}<br>"
            "Records: %{value:,}<br>"
            "Share: %{percent}"
            "<extra></extra>"
        ),
    )

    figure.update_layout(
        height=390,
        margin=dict(l=10, r=10, t=60, b=10),
        legend_title_text="Classification",
    )

    st.plotly_chart(
        figure,
        width="stretch",
    )


def render_recent_telemetry(records: list[dict]) -> None:
    """Render the latest 20 records returned by the API."""

    st.subheader("Recent telemetry records")

    if not records:
        st.info("No recent telemetry records are available.")
        return

    st.caption(
        "Latest 20 records from the historical dataset, "
        "ordered by recorded timestamp."
    )

    dataframe = pd.DataFrame(records)

    if "recorded_at" in dataframe.columns:
        dataframe["recorded_at"] = pd.to_datetime(
            dataframe["recorded_at"],
            errors="coerce",
        )

    if "delay_probability" in dataframe.columns:
        dataframe["delay_probability"] = (
            pd.to_numeric(
                dataframe["delay_probability"],
                errors="coerce",
            ) * 100
        )

    st.dataframe(
        dataframe,
        width="stretch",
        hide_index=True,
        column_config={
            "telemetry_id": st.column_config.NumberColumn(
                "Telemetry ID",
                format="%d",
            ),
            "recorded_at": st.column_config.DatetimeColumn(
                "Recorded at",
                format="YYYY-MM-DD HH:mm",
            ),
            "iot_temperature": st.column_config.NumberColumn(
                "Temperature (°C)",
                format="%.2f",
            ),
            "delay_probability": st.column_config.ProgressColumn(
                "Delay probability",
                min_value=0,
                max_value=100,
                format="%.1f%%",
            ),
        },
    )


def render_dataset_period(summary: dict) -> None:
    """Display the historical coverage of the dataset."""

    st.caption(
        f"Historical dataset coverage: "
        f"{summary['first_record']} to {summary['latest_record']}"
    )