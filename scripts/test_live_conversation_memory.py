
from uuid import uuid4

from langchain_core.messages import HumanMessage
import re
from app.agents.graph import invoke_agent_graph, agent_graph


def make_state(question: str) -> dict:
    """Create a fresh state containing only the new user turn."""

    return {
        "question": question,
        "intent": "general_question",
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


def main():
    print("========== LIVE CONVERSATION MEMORY TEST ==========")

    session_a = f"live-memory-a-{uuid4().hex}"
    session_b = f"live-memory-b-{uuid4().hex}"

    reference = f"CC-{uuid4().hex[:12].upper()}"

    # -----------------------------------------
    # TEST 1: First turn in Session A
    # -----------------------------------------
    question_1 = (
        f"Please remember this exact shipment reference: {reference}. "
        "Just acknowledge that you will use it in this conversation."
    )

    result_1 = invoke_agent_graph(
        make_state(question_1),
        thread_id=session_a,
    )

    assert result_1["answer"].strip()

    print("TEST 1 - Session A first turn completed: PASS")
    print("Assistant:", result_1["answer"])

    # -----------------------------------------
    # TEST 2: Follow-up in Session A
    # -----------------------------------------
    question_2 = (
        "What was the exact shipment reference I asked you "
        "to remember earlier in this conversation? "
        "Return only the reference."
    )

    result_2 = invoke_agent_graph(
        make_state(question_2),
        thread_id=session_a,
    )

    print("\nSession A follow-up answer:", result_2["answer"])

    normalize = lambda value: re.sub(
        r"[^A-Za-z0-9]",
        "",
        value,
    ).casefold()

    assert normalize(reference) in normalize(result_2["answer"]), (
        "Session A did not correctly recall its previous reference."
    )

    print("TEST 2 - Session A recalls previous context: PASS")

    # -----------------------------------------
    # TEST 3: Session A checkpoint history
    # -----------------------------------------
    snapshot_a = agent_graph.get_state({
        "configurable": {
            "thread_id": session_a,
        }
    })

    history_a = snapshot_a.values.get("messages", [])

    assert any(
        isinstance(message, HumanMessage)
        and reference in message.content
        for message in history_a
    )

    print("TEST 3 - Session A checkpoint retains history: PASS")

    # -----------------------------------------
    # TEST 4: Independent Session B
    # -----------------------------------------
    question_b = (
        "What exact shipment reference did I give you earlier "
        "in this conversation? If I have not given you one, "
        "say that you do not know."
    )

    result_b = invoke_agent_graph(
        make_state(question_b),
        thread_id=session_b,
    )

    print("\nSession B answer:", result_b["answer"])

    assert normalize(reference) not in normalize(result_b["answer"]), (
        "Session B appears to have accessed Session A's reference."
    )

    print("TEST 4 - Session B cannot access Session A's reference: PASS")

    # -----------------------------------------
    # TEST 5: Session B checkpoint isolation
    # -----------------------------------------
    snapshot_b = agent_graph.get_state({
        "configurable": {
            "thread_id": session_b,
        }
    })

    history_b = snapshot_b.values.get("messages", [])

    assert not any(
        isinstance(message, HumanMessage)
        and reference in message.content
        for message in history_b
    )

    print("TEST 5 - Session B checkpoint is isolated: PASS")

    print("\nALL LIVE CONVERSATION MEMORY TESTS: PASS")


if __name__ == "__main__":
    main()
