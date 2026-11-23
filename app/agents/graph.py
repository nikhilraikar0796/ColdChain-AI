
from uuid import uuid4

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver

from app.agents.state import ColdChainAgentState
from app.agents.nodes import (
    agent_node,
    response_node,
    agent_tool_node,
)


AGENT_RECURSION_LIMIT = 15

agent_checkpointer = InMemorySaver()


def route_after_agent(state: ColdChainAgentState) -> str:
    messages = state.get("messages", [])

    if not messages:
        return "finish"

    last_message = messages[-1]

    if getattr(last_message, "tool_calls", None):
        return "tools"

    return "finish"


def build_agent_graph(checkpointer=None):
    workflow = StateGraph(ColdChainAgentState)

    workflow.add_node("agent", agent_node)
    workflow.add_node("tools", agent_tool_node)
    workflow.add_node("response", response_node)

    workflow.add_edge(START, "agent")

    workflow.add_conditional_edges(
        "agent",
        route_after_agent,
        {
            "tools": "tools",
            "finish": "response",
        },
    )

    workflow.add_edge("tools", "agent")
    workflow.add_edge("response", END)

    return workflow.compile(checkpointer=checkpointer)


agent_graph = build_agent_graph(
    checkpointer=agent_checkpointer
)


def invoke_agent_graph(
    state: ColdChainAgentState,
    thread_id: str | None = None,
):
    """
    Invoke ColdChain-AI with session memory and bounded execution.

    Previous messages are restored from the checkpoint.
    Only new messages should be supplied for an existing session.
    """

    if thread_id is None:
        thread_id = f"coldchain-{uuid4().hex}"

    if not isinstance(thread_id, str) or not thread_id.strip():
        raise ValueError("thread_id must be a non-empty string.")

    invocation_state = dict(state)

    # Read the existing checkpoint for this session.
    config = {
        "configurable": {
            "thread_id": thread_id,
        }
    }

    snapshot = agent_graph.get_state(config)

    previous_messages = (
        snapshot.values.get("messages", [])
        if snapshot.values
        else []
    )

    # Calculate the starting index for current-turn evidence.
    turn_start_index = len(previous_messages)

    # Reset all per-turn evidence and response fields.
    invocation_state.update({
        "turn_start_index": turn_start_index,
        "sql_results": [],
        "sop_context": [],
        "rule_results": [],
        "answer": "",
        "sources": [],
        "errors": [],
    })

    return agent_graph.invoke(
        invocation_state,
        config={
            "recursion_limit": AGENT_RECURSION_LIMIT,
            "configurable": {
                "thread_id": thread_id,
            },
        },
    )
