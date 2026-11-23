
from typing import Annotated, Any, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class ColdChainAgentState(TypedDict):
    """Shared state for the ColdChain-AI LangGraph workflow."""

    question: str
    intent: str

    # Complete conversation history, including AI and tool messages.
    messages: Annotated[list[AnyMessage], add_messages]

    # Index of the first message belonging to the current turn.
    # Used to separate current-turn evidence from conversation history.
    turn_start_index: int

    # Retrieved information for the current turn.
    sql_results: list[dict[str, Any]]
    sop_context: list[str]
    rule_results: list[dict[str, Any]]

    # Final response and traceability for the current turn.
    answer: str
    sources: list[str]
    errors: list[str]
