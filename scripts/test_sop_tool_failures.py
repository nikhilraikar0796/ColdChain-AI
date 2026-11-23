
from typing import Annotated, TypedDict
from unittest.mock import patch

from langchain_core.documents import Document
from langchain_core.messages import AnyMessage, AIMessage
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode

from app.rag.tools import search_cold_chain_sop


class TestState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]


def run_tool_node():
    tool_node = ToolNode(
        [search_cold_chain_sop],
        handle_tool_errors=True,
    )

    workflow = StateGraph(TestState)
    workflow.add_node("tools", tool_node)
    workflow.add_edge(START, "tools")
    workflow.add_edge("tools", END)

    test_graph = workflow.compile()

    message = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "search_cold_chain_sop",
                "args": {
                    "query": "temperature breach procedure",
                    "limit": 3,
                },
                "id": "sop-failure-test",
                "type": "tool_call",
            }
        ],
    )

    return test_graph.invoke({"messages": [message]})


def check_tool_error(result, scenario):
    tool_message = result["messages"][-1]

    assert tool_message.name == "search_cold_chain_sop"
    assert tool_message.status == "error", (
        f"{scenario}: Expected error status, "
        f"got {tool_message.status}"
    )

    print(f"{scenario}: PASS")
    print(f"  Error: {tool_message.content}")


def test_vector_store_failure():
    with patch(
        "app.rag.tools.search_vector_store",
        side_effect=RuntimeError(
            "Simulated vector store failure"
        ),
    ):
        result = run_tool_node()

    check_tool_error(
        result,
        "TEST 1 - Vector store failure",
    )


def test_malformed_metadata():
    malformed_document = Document(
        page_content="Temperature control procedure.",
        metadata={},
    )

    with patch(
        "app.rag.tools.search_vector_store",
        return_value=[malformed_document],
    ):
        result = run_tool_node()

    check_tool_error(
        result,
        "TEST 2 - Malformed metadata",
    )


def test_empty_retrieval():
    with patch(
        "app.rag.tools.search_vector_store",
        return_value=[],
    ):
        result = run_tool_node()

    tool_message = result["messages"][-1]

    assert tool_message.name == "search_cold_chain_sop"
    assert tool_message.status != "error", (
        "Empty retrieval should not be treated as an exception."
    )

    print("TEST 3 - Empty retrieval: PASS")
    print(f"  Result: {tool_message.content}")


def main():
    print("========== SOP TOOL FAILURE TESTS ==========")

    test_vector_store_failure()
    test_malformed_metadata()
    test_empty_retrieval()

    print("\nALL SOP TOOL FAILURE TESTS: PASS")


if __name__ == "__main__":
    main()
