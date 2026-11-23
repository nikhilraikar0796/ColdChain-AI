
from langchain_core.messages import HumanMessage

from app.agents.graph import invoke_agent_graph


def main():
    print("========== AGENT EVIDENCE QUALITY TEST ==========")

    question = (
        "Retrieve the latest 3 temperature review candidates "
        "from the database. Using the official SOP, explain "
        "the dispatcher actions when fresh perishable cargo "
        "exceeds 4 degrees Celsius. Can these records be "
        "confirmed as fresh-perishable breaches?"
    )

    initial_state = {
        "question": question,
        "intent": "",
        "messages": [
            HumanMessage(content=question)
        ],
        "sql_results": [],
        "sop_context": [],
        "rule_results": [],
        "answer": "",
        "sources": [],
        "errors": [],
    }

    result = invoke_agent_graph(initial_state)

    sql_results = result.get("sql_results", [])
    sop_context = result.get("sop_context", [])
    sources = result.get("sources", [])

    print("\n1. SQL EVIDENCE VALIDATION")

    if len(sql_results) != 3:
        raise AssertionError(
            f"Expected 3 SQL records, got {len(sql_results)}."
        )

    required_sql_fields = {
        "telemetry_id",
        "iot_temperature",
        "temperature_above_4c",
        "applicability_note",
    }

    for record in sql_results:
        missing = required_sql_fields - set(record.keys())

        if missing:
            raise AssertionError(
                f"Missing SQL fields: {missing}"
            )

    for record in sql_results:
        print(
            "Telemetry ID:",
            record["telemetry_id"],
            "| Temperature:",
            record["iot_temperature"],
            "| Above 4C:",
            record["temperature_above_4c"],
        )

    print("SQL STRUCTURE: PASS")

    print("\n2. SOP EVIDENCE VALIDATION")

    combined_sop_context = "\n".join(sop_context).lower()

    expected_sop_terms = [
        "auxiliary cooling unit",
        "emergency cold-storage facility",
        "greater than 1 hour",
    ]

    for term in expected_sop_terms:
        if term not in combined_sop_context:
            raise AssertionError(
                f"Missing SOP instruction: {term}"
            )

    print("Dispatcher cooling instruction: FOUND")
    print("Emergency cold-storage instruction: FOUND")
    print("ETA condition: FOUND")
    print("SOP CONTENT: PASS")

    print("\n3. SOURCE METADATA VALIDATION")

    combined_sources = "\n".join(sources).lower()

    expected_sources = [
        "vw_temperature_review_candidates",
        "cold_chain_incident_sop_v2.md",
        "section 1",
    ]

    for expected in expected_sources:
        if expected not in combined_sources:
            raise AssertionError(
                f"Expected source metadata missing: {expected}"
            )

    for source in sources:
        print("-", source)

    print("SOURCE METADATA: PASS")

    print("\n4. FINAL ANSWER VALIDATION")

    answer = result.get("answer", "")

    if not answer.strip():
        raise AssertionError("Final answer is empty.")

    if "cargo category" not in answer.lower():
        raise AssertionError(
            "Final answer does not mention cargo category."
        )

    if "【source:" in answer.lower():
        raise AssertionError(
            "Unsupported citation marker found in final answer."
        )

    print("Unsupported citation markers: NONE")

    print("Final answer generated: YES")
    print("Cargo-category limitation mentioned: YES")
    print("FINAL ANSWER: PASS")

    print("\nAGENT EVIDENCE QUALITY TEST: PASS")


if __name__ == "__main__":
    main()
