
from langchain_core.messages import HumanMessage

from app.agents.graph import invoke_agent_graph


def main():
    print("========== AGENT EVIDENCE COLLECTION TEST ==========")

    question = (
        "Retrieve the latest 3 temperature review candidates "
        "from the database. Using the official SOP, explain "
        "the dispatcher actions when fresh perishable cargo "
        "exceeds 4 degrees Celsius. Can these records be "
        "confirmed as fresh-perishable breaches?"
    )

    print("\nQuestion:")
    print(question)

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

    print("\nEVIDENCE COLLECTION SUMMARY")
    print("---------------------------")

    print(
        "SQL records collected:",
        len(result.get("sql_results", [])),
    )

    print(
        "SOP sections collected:",
        len(result.get("sop_context", [])),
    )

    print("\nSOURCES:")
    for source in result.get("sources", []):
        print("-", source)

    if not result.get("sql_results"):
        raise AssertionError(
            "SQL evidence was not collected."
        )

    if not result.get("sop_context"):
        raise AssertionError(
            "SOP evidence was not collected."
        )

    if not result.get("sources"):
        raise AssertionError(
            "Source metadata was not collected."
        )

    if not result.get("answer", "").strip():
        raise AssertionError(
            "Final answer is empty."
        )

    print("\nFINAL ANSWER:")
    print(result["answer"])

    print("\nAGENT EVIDENCE COLLECTION TEST: PASS")


if __name__ == "__main__":
    main()
