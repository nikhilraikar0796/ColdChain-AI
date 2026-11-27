
from typing import Annotated, Any, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class ColdChainAgentState(TypedDict):
    # Current user request
    question: str
    intent: str

    # Conversation history
    messages: Annotated[list[AnyMessage], add_messages]

    # Current-turn boundary
    turn_start_index: int

    # Retrieved evidence
    sql_results: list[dict[str, Any]]
    sop_context: list[str]
    sop_results: list[dict[str, Any]]
    rule_results: list[dict[str, Any]]

    # Evidence orchestration
    required_evidence: list[str]
    validated_evidence: list[str]
    validation_attempts: int
    evidence_validation_status: str
    recovery_instruction: str

    # Final response and diagnostics
    answer: str
    sources: list[str]
    errors: list[str]

    # Final response grounding diagnostics
    response_validation_status: str
    response_used_fallback: bool
    response_validation_issues: list[str]
