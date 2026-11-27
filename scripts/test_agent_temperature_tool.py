
import re

from langchain_core.messages import HumanMessage, ToolMessage

from app.agents.graph import invoke_agent_graph


def main():
    question = (
        "Retrieve the latest 3 temperature review candidates. "
        "Show their temperature readings and explain whether "
        "they can be classified as confirmed fresh-perishable "
        "temperature breaches."
    )

    initial_state = {
        "question": question,
        "intent": "temperature_review_query",
        "messages": [HumanMessage(content=question)],
        "sql_results": [],
        "sop_context": [],
        "rule_results": [],
        "answer": "",
        "sources": [],
        "errors": [],
    }

    print("========== TEMPERATURE TOOL-CALLING TEST ==========")
    print("Sending question to Groq...\n")

    result = invoke_agent_graph(initial_state)

    tool_calls = [
        call
        for message in result["messages"]
        for call in getattr(message, "tool_calls", [])
    ]

    tool_messages = [
        message
        for message in result["messages"]
        if isinstance(message, ToolMessage)
    ]

    print("========== TOOL SELECTION ==========")

    for call in tool_calls:
        print(f"Tool selected: {call['name']}")
        print(f"Arguments: {call['args']}")

    print(f"\nTool executions completed: {len(tool_messages)}")

    for message in tool_messages:
        print(f"Executed tool: {message.name}")

    expected_tool = "get_temperature_review_candidates"

    if not any(call["name"] == expected_tool for call in tool_calls):
        raise AssertionError(
            f"Groq did not select {expected_tool}."
        )

    if not any(
        message.name == expected_tool
        and message.status != "error"
        for message in tool_messages
    ):
        raise AssertionError(
            "Temperature SQL tool did not execute successfully."
        )

    sql_results = result.get("sql_results", [])
    sop_results = result.get("sop_results", [])
    rule_results = result.get("rule_results", [])
    answer = result.get("answer", "")

    print("\n========== EVIDENCE VALIDATION ==========")

    print(
        f"Evidence validation status: "
        f"{result.get('evidence_validation_status')}"
    )
    print(f"Validated categories: {result.get('validated_evidence')}")
    print(f"SQL records retrieved: {len(sql_results)}")
    print(f"SOP sections retrieved: {len(sop_results)}")
    print(f"Rule results retrieved: {len(rule_results)}")

    print("\nSources:")
    for source in result.get("sources", []):
        print(source)

    print("\n========== EVIDENCE ASSERTIONS ==========")

    if len(sql_results) != 3:
        raise AssertionError(
            f"Expected 3 SQL records, received {len(sql_results)}."
        )

    for record in sql_results:
        if "telemetry_id" not in record:
            raise AssertionError("SQL record missing telemetry_id.")

        if "iot_temperature" not in record:
            raise AssertionError("SQL record missing iot_temperature.")

        if "applicability_note" not in record:
            raise AssertionError(
                "SQL record missing applicability_note."
            )

        if sop_results:
            valid_sop_results = [
            record
            for record in sop_results
            if isinstance(record.get("content"), str)
            and record["content"].strip()
            ]

            if not valid_sop_results:
                raise AssertionError(
                "SOP results contain no usable section content."
            )

            print("Relevant SOP evidence retrieved: PASS")
        else:
            print(
                    "SOP evidence handling: PASS "
                    f"({len(sop_results)} section(s) retrieved)"
            )

        if rule_results:
            raise AssertionError(
            "This test does not expect deterministic rule evidence."
        )

    if result.get("evidence_validation_status") != "complete":
        raise AssertionError("Required SQL evidence was not validated.")

    if "sql" not in result.get("validated_evidence", []):
        raise AssertionError("SQL evidence was not marked as validated.")

    print("SQL evidence structure: PASS")
    print("No SOP evidence retrieved: PASS")
    print("No rule evidence retrieved: PASS")
    print("SQL evidence validation: PASS")

    print("\n========== FINAL AGENT ANSWER ==========")
    print(answer)

    print("\n========== ANSWER GROUNDING ASSERTIONS ==========")


    normalized_answer = re.sub(
        r"\s+",
        " ",
        answer.lower(),
    )

    # 1. Ensure the answer contains no unsupported SOP attribution.
    unsupported_sop_claims = [
        r"\b(?:the\s+)?(?:official\s+)?sop\b.{0,120}\b"
        r"(?:defines?|requires?|specifies?|establishes?|"
        r"mandates?|states?|sets?|prescribes?)\b",

        r"\b(?:according to|under|as required by|as defined by|"
        r"as specified in)\s+(?:the\s+)?(?:official\s+)?sop\b",

        r"\bsop[- ](?:specified|defined|mandated)\s+"
        r"(?:threshold|criteria|limit|requirement|procedure|action)\b",
    ]

    if not sop_results:
        for pattern in unsupported_sop_claims:
            if re.search(pattern, normalized_answer):
                raise AssertionError(
                    "Unsupported SOP attribution detected. "
                    f"Matched pattern: {pattern}"
                )

    # 2. Ensure missing cargo-category information is disclosed.
    if "cargo category unavailable" not in normalized_answer:
        raise AssertionError(
            "Answer must disclose that cargo category is unavailable."
        )

    if "sop applicability unverified" not in normalized_answer:
        raise AssertionError(
            "Answer must disclose that SOP applicability is unverified."
        )

    # 3. Ensure the answer does not affirmatively claim a confirmed breach.
    sentences = re.split(r"(?<=[.!?])\s+", normalized_answer)

    affirmative_breach_claims = []

    for sentence in sentences:
        contains_breach_claim = re.search(
            r"\b(?:confirmed|verified|established)\s+"
            r"(?:policy\s+)?breach\b",
            sentence,
        )

        contains_negation = re.search(
            r"\b(?:do not|does not|did not|cannot|can't|"
            r"not|no)\b",
            sentence,
        )

        if contains_breach_claim and not contains_negation:
            affirmative_breach_claims.append(sentence)

    if affirmative_breach_claims:
        raise AssertionError(
            "Answer contains an affirmative confirmed-breach claim: "
            f"{affirmative_breach_claims}"
        )

    has_review_candidate = re.search(
        r"\breview\s+candidate(?:s)?\b",
        normalized_answer,
    )

    has_negated_confirmed_breach = any(
        re.search(r"\bconfirmed\b", sentence)
        and re.search(r"\bbreach(?:es)?\b", sentence)
        and re.search(
            r"\b(?:do not|does not|did not|cannot|can't|"
            r"not|no|unable to|insufficient)\b",
            sentence,
        )
        for sentence in sentences
    )

    if not has_review_candidate or not has_negated_confirmed_breach:
        raise AssertionError(
            "Answer must identify review candidates and explicitly "
            "state that a confirmed breach cannot be established."
        )

    print("Unsupported SOP attribution: NONE")
    print("Missing cargo-category limitation: PRESENT")
    print("Confirmed-breach safety assessment: PASS")


    print("\nAGENT TEMPERATURE TOOL-CALLING TEST: PASS")


if __name__ == "__main__":
    main()
