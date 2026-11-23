
from unittest.mock import patch, Mock
from typing import Annotated, TypedDict

from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langchain_core.messages import AnyMessage
from langchain_core.messages import AIMessage
from langgraph.prebuilt import ToolNode

from app.db.tools import get_telemetry_overview

class TestState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]

def run_tool_node():
    tool_node = ToolNode(
        [get_telemetry_overview],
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
                "name": "get_telemetry_overview",
                "args": {"limit": 3},
                "id": "sql-failure-test",
                "type": "tool_call",
            }
        ],
    )

    return test_graph.invoke({"messages": [message]})


def check_tool_error(result, scenario):
    tool_message = result["messages"][-1]

    assert tool_message.status == "error", (
        f"{scenario}: Expected error status, "
        f"got {tool_message.status}"
    )

    assert tool_message.name == "get_telemetry_overview"

    print(f"{scenario}: PASS")
    print(f"  Error: {tool_message.content}")


def test_connection_failure():
    with patch(
        "app.db.tools.get_db_connection",
        side_effect=RuntimeError("Simulated database connection failure"),
    ):
        result = run_tool_node()

    check_tool_error(result, "TEST 1 - Connection failure")


def test_query_failure():
    mock_cursor = Mock()
    mock_cursor.execute.side_effect = RuntimeError(
        "Simulated SQL execution failure"
    )

    mock_connection = Mock()
    mock_connection.cursor.return_value = mock_cursor

    with patch(
        "app.db.tools.get_db_connection",
        return_value=mock_connection,
    ):
        result = run_tool_node()

    check_tool_error(result, "TEST 2 - Query execution failure")

    assert mock_cursor.close.called
    assert mock_connection.close.called

    print("  Cursor cleanup: PASS")
    print("  Connection cleanup: PASS")


def test_fetch_failure():
    mock_cursor = Mock()
    mock_cursor.description = [("telemetry_id",)]
    mock_cursor.fetchall.side_effect = RuntimeError(
        "Simulated SQL fetch failure"
    )

    mock_connection = Mock()
    mock_connection.cursor.return_value = mock_cursor

    with patch(
        "app.db.tools.get_db_connection",
        return_value=mock_connection,
    ):
        result = run_tool_node()

    check_tool_error(result, "TEST 3 - Fetch failure")

    assert mock_cursor.close.called
    assert mock_connection.close.called

    print("  Cursor cleanup: PASS")
    print("  Connection cleanup: PASS")


def main():
    print("========== SQL TOOL FAILURE TESTS ==========")

    test_connection_failure()
    test_query_failure()
    test_fetch_failure()

    print("\nALL SQL TOOL FAILURE TESTS: PASS")


if __name__ == "__main__":
    main()
