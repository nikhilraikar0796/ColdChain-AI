
from typing import TypedDict

from langgraph.graph import StateGraph, START
from langgraph.errors import GraphRecursionError


class TestState(TypedDict):
    count: int


def looping_node(state: TestState):
    return {"count": state["count"] + 1}


def main():
    workflow = StateGraph(TestState)

    workflow.add_node("loop", looping_node)
    workflow.add_edge(START, "loop")
    workflow.add_edge("loop", "loop")

    test_graph = workflow.compile()

    try:
        test_graph.invoke(
            {"count": 0},
            config={"recursion_limit": 2},
        )

        print("TEST FAILED: Expected GraphRecursionError")

    except GraphRecursionError:
        print(
            "TEST PASSED: GraphRecursionError raised "
            "when recursion limit is exceeded"
        )


if __name__ == "__main__":
    main()
