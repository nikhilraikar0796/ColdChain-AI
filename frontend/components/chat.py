
import streamlit as st

from frontend.services.api_client import APIError, send_chat_message


def extract_rule_results(payload) -> tuple[list, dict]:
    """Unwrap MCP rule results into individual deterministic rule records."""

    extracted = []
    summary = {}

    if isinstance(payload, dict):
        if isinstance(payload.get("summary"), dict):
            summary = payload["summary"]

        if "rule_results" in payload:
            nested = payload["rule_results"]
            if isinstance(nested, list):
                for item in nested:
                    rules, _ = extract_rule_results(item)
                    extracted.extend(rules)
            else:
                rules, _ = extract_rule_results(nested)
                extracted.extend(rules)

        elif payload.get("rule_id"):
            extracted.append(payload)

    elif isinstance(payload, list):
        for item in payload:
            rules, item_summary = extract_rule_results(item)
            extracted.extend(rules)

            if item_summary:
                summary = item_summary

    return extracted, summary


def render_status(status: str) -> None:
    """Display a readable deterministic rule status."""

    normalized = str(status).strip().lower()

    if normalized == "triggered":
        st.error("TRIGGERED")
    elif normalized == "not_triggered":
        st.success("NOT TRIGGERED")
    elif normalized == "not_evaluable":
        st.warning("NOT EVALUABLE")
    else:
        st.info(str(status).upper())


def render_rule_results(rule_results: list) -> None:
    """Display deterministic rule results as individual evidence cards."""

    rules, summary = extract_rule_results(rule_results)

    if not rules:
        st.caption("No individual rule results were returned.")
        return

    if summary:
        st.markdown("**Evaluation summary**")

        col1, col2, col3 = st.columns(3)

        col1.metric("Total rules", summary.get("total_rules", 0))
        col2.metric("Triggered", summary.get("triggered_count", 0))
        col3.metric("Not evaluable", summary.get("not_evaluable_count", 0))

    for rule in rules:
        with st.container(border=True):
            header_col, status_col = st.columns([3, 1])

            with header_col:
                st.markdown(
                    f"**{rule.get('rule_id', 'Unknown')} — "
                    f"{rule.get('rule_name', 'Unnamed rule')}**"
                )

            with status_col:
                render_status(rule.get("status", "Unknown"))

            if rule.get("severity"):
                st.caption(f"Severity: {rule['severity'].upper()}")

            if rule.get("message"):
                st.write(rule["message"])

            evidence = rule.get("evidence", {})

            if isinstance(evidence, dict) and evidence:
                st.markdown("**Evidence values**")
                st.table(
                    [
                        {"Field": key, "Value": str(value)}
                        for key, value in evidence.items()
                    ]
                )

            action = rule.get("recommended_action")

            if action:
                st.markdown("**Recommended action**")
                st.write(action)

            limitations = rule.get("limitations", [])

            if limitations:
                st.markdown("**Limitations**")
                for limitation in limitations:
                    st.warning(str(limitation))


def render_evidence_section(title: str, records: list) -> None:
    """Display SQL or SOP evidence in an expandable section."""

    if not records:
        st.caption(f"No {title.lower()} returned for this request.")
        return

    with st.expander(f"{title} ({len(records)})", expanded=False):
        for index, record in enumerate(records, start=1):
            st.markdown(f"**Result {index}**")

            if isinstance(record, dict):
                st.json(record)
            else:
                st.write(record)


def render_evidence(response: dict) -> None:
    """Display structured evidence and validation information."""

    sql_results = response.get("sql_results", [])
    sop_results = response.get("sop_results", [])
    rule_results = response.get("rule_results", [])
    sources = response.get("sources", [])
    errors = response.get("errors", [])

    with st.expander("Evidence and intelligence", expanded=False):

        st.markdown("### Validation overview")

        col1, col2 = st.columns(2)

        with col1:
            st.metric(
                "Evidence validation",
                response.get("evidence_validation_status", "Unknown"),
            )

        with col2:
            st.metric(
                "Response validation",
                response.get("response_validation_status", "Unknown"),
            )

        if response.get("response_validation_issues"):
            st.warning("Response validation issues")
            for issue in response["response_validation_issues"]:
                st.write(f"- {issue}")

        if response.get("response_used_fallback"):
            st.warning("A grounded fallback response was used.")

        st.divider()

        st.markdown("### Deterministic rule evaluation")
        render_rule_results(rule_results)

        st.divider()

        st.markdown("### Supporting evidence")

        render_evidence_section("SQL evidence", sql_results)
        render_evidence_section("SOP references", sop_results)

        st.markdown("### Verified sources")

        if sources:
            for source in sources:
                st.write(f"- {source}")
        else:
            st.caption("No sources returned.")

        if errors:
            st.divider()
            st.markdown("### Backend diagnostics")
            for error in errors:
                st.warning(str(error))


def render_chat_interface() -> None:
    """Render the conversational AI assistant."""

    st.subheader("ColdChain AI assistant")

    st.caption(
        "Ask questions about telemetry, shipment risk, "
        "temperature conditions, SOPs, and deterministic rule evaluations."
    )

    if "coldchain_conversation_id" not in st.session_state:
        st.session_state.coldchain_conversation_id = None

    if "coldchain_chat_history" not in st.session_state:
        st.session_state.coldchain_chat_history = []

    for item in st.session_state.coldchain_chat_history:

        with st.chat_message(item["role"]):
            st.markdown(item["content"])

            if item["role"] == "assistant" and item.get("response"):
                render_evidence(item["response"])

    prompt = st.chat_input(
        "Ask ColdChain AI about your logistics data..."
    )

    if not prompt:
        return

    st.session_state.coldchain_chat_history.append(
        {
            "role": "user",
            "content": prompt,
        }
    )

    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):

        with st.spinner("Analysing telemetry and evidence..."):

            try:
                response = send_chat_message(
                    message=prompt,
                    conversation_id=(
                        st.session_state.coldchain_conversation_id
                    ),
                )

                st.session_state.coldchain_conversation_id = (
                    response["conversation_id"]
                )

                answer = response.get(
                    "answer",
                    "The assistant returned no answer.",
                )

                st.markdown(answer)
                render_evidence(response)

                st.session_state.coldchain_chat_history.append(
                    {
                        "role": "assistant",
                        "content": answer,
                        "response": response,
                    }
                )

            except APIError as exc:

                error_message = str(exc)
                st.error(error_message)

                st.session_state.coldchain_chat_history.append(
                    {
                        "role": "assistant",
                        "content": error_message,
                    }
                )
