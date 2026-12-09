
"""LangGraph orchestration for the ColdChain-AI agent."""
import re
from uuid import uuid4
import logging
import re
import time
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.prebuilt import ToolNode

from app.agents.state import ColdChainAgentState
from app.agents.nodes import (
    agent_node,
    create_agent_node,
    response_node,
    agent_tool_node,
    _collect_evidence,
)


AGENT_RECURSION_LIMIT = 15
MAX_EVIDENCE_VALIDATION_ATTEMPTS = 2

agent_checkpointer = InMemorySaver()
mcp_agent_checkpointer = InMemorySaver()

# The original local graph remains available for existing tests.
agent_graph = None

# Initialized separately when the MCP tools are discovered.
mcp_agent_graph = None

logger = logging.getLogger(__name__)

def route_after_agent(state: ColdChainAgentState) -> str:
    messages = state.get("messages", [])

    if not messages:
        return "validate_evidence"

    last_message = messages[-1]

    if getattr(last_message, "tool_calls", None):
        return "tools"

    return "validate_evidence"



def evidence_validation_node(
    state: ColdChainAgentState,
) -> dict:
    """
    Collect and validate evidence from successful tool messages
    belonging to the current conversation turn.
    """

    start_time = time.perf_counter()

    evidence = _collect_evidence(
        state.get("messages", []),
        state.get("turn_start_index", 0),
    )

    required = set(state.get("required_evidence", []))

    available_evidence = {
        "sql": bool(evidence["sql_results"]),
        "sop": bool(evidence["sop_results"]),
        "rules": bool(evidence["rule_results"]),
    }

    supported_categories = {"sql", "sop", "rules"}
    unsupported = required - supported_categories

    if unsupported:
        raise ValueError(
            f"Unsupported evidence categories: {sorted(unsupported)}"
        )

    validated = [
        category
        for category in ("sql", "sop", "rules")
        if category in required and available_evidence[category]
    ]

    missing = required - set(validated)
    attempts = state.get("validation_attempts", 0) + 1

    status = "incomplete" if missing else "complete"

    validation_errors = [
        error
        for error in state.get("errors", [])
        if not error.startswith(
            "Required evidence was not retrieved:"
        )
    ]

    if missing and attempts >= MAX_EVIDENCE_VALIDATION_ATTEMPTS:
        validation_errors.append(
            "Required evidence was not retrieved after recovery: "
            + ", ".join(sorted(missing))
        )

    logger.info(
        "Evidence validation completed",
        extra={
            "evidence_status": status,
            "required_categories": sorted(required),
            "validated_categories": sorted(validated),
            "missing_categories": sorted(missing),
            "validation_attempt": attempts,
            "duration_ms": round(
                (time.perf_counter() - start_time) * 1000,
                2,
            ),
        },
    )

    return {
        "sql_results": evidence["sql_results"],
        "sop_context": evidence["sop_context"],
        "sop_results": evidence["sop_results"],
        "rule_results": evidence["rule_results"],
        "sources": evidence["sources"],
        "validated_evidence": validated,
        "validation_attempts": attempts,
        "evidence_validation_status": status,
        "errors": validation_errors,
    }


def evidence_recovery_node(
    state: ColdChainAgentState,
) -> dict:
    """
    Prepare a targeted instruction for one evidence-retrieval
    recovery attempt.
    """

    required = set(state.get("required_evidence", []))
    validated = set(state.get("validated_evidence", []))
    missing = required - validated

    if not missing:
        return {"recovery_instruction": ""}

    tool_guidance = {
        "sql": (
            "Retrieve the required operational telemetry using "
            "the appropriate SQL tool."
        ),
        "sop": (
            "Retrieve relevant official procedures using "
            "search_cold_chain_sop."
        ),
        "rules": (
            "Evaluate the required deterministic rules using "
            "evaluate_cold_chain_rules. Use an actual telemetry_id "
            "from retrieved records or explicitly provided by "
            "the user. Never invent an ID."
        ),
    }

    instructions = "\n".join(
        f"- {tool_guidance[category]}"
        for category in ("sql", "sop", "rules")
        if category in missing
    )

    recovery_instruction = (
        "EVIDENCE RECOVERY ATTEMPT\n\n"
        "The previous retrieval attempt did not provide all "
        "required evidence categories.\n\n"
        f"Missing categories: {', '.join(sorted(missing))}\n\n"
        "Retrieve only the missing evidence categories. "
        "Preserve all existing evidence and do not repeat "
        "successful retrievals unnecessarily.\n\n"
        f"{instructions}\n\n"
        "If the available tools or data cannot provide the "
        "required evidence, do not fabricate it. Finish the "
        "retrieval attempt honestly."
    )

    return {
        "recovery_instruction": recovery_instruction,
    }


def route_after_evidence_validation(
    state: ColdChainAgentState,
) -> str:
    status = state.get("evidence_validation_status", "incomplete")
    attempts = state.get("validation_attempts", 0)

    if status == "complete":
        return "response"

    if attempts < MAX_EVIDENCE_VALIDATION_ATTEMPTS:
        return "recover"

    return "response"


def build_agent_graph(checkpointer=None, tools=None):
    """
    Build a graph using either local tools or supplied MCP tools.
    """

    workflow = StateGraph(ColdChainAgentState)

    if tools is None:
        selected_agent_node = agent_node
        selected_tool_node = agent_tool_node
    else:
        if not tools:
            raise ValueError(
                "Cannot build an agent graph without tools."
            )

        selected_agent_node = create_agent_node(tools)
        selected_tool_node = ToolNode(
            tools,
            handle_tool_errors=True,
        )

    workflow.add_node("agent", selected_agent_node)
    workflow.add_node("tools", selected_tool_node)

    workflow.add_node(
        "validate_evidence",
        evidence_validation_node,
    )

    workflow.add_node("response", response_node)

    workflow.add_node(
        "recover",
        evidence_recovery_node,
    )

    workflow.add_edge(START, "agent")

    workflow.add_conditional_edges(
        "agent",
        route_after_agent,
        {
            "tools": "tools",
            "validate_evidence": "validate_evidence",
        },
    )

    workflow.add_edge("tools", "agent")

    workflow.add_conditional_edges(
        "validate_evidence",
        route_after_evidence_validation,
        {
            "recover": "recover",
            "response": "response",
        },
    )

    workflow.add_edge("recover", "agent")
    workflow.add_edge("response", END)

    return workflow.compile(checkpointer=checkpointer)


def initialize_mcp_agent_graph(tools, checkpointer=None):
    """
    Initialize the MCP-enabled graph after remote tool discovery.

    A supplied checkpointer is used for durable runtime persistence.
    The in-memory checkpointer remains the default for tests and
    local development.
    """

    global mcp_agent_graph

    if not tools:
        raise ValueError(
            "MCP agent initialization requires discovered tools."
        )

    selected_checkpointer = (
        checkpointer
        if checkpointer is not None
        else mcp_agent_checkpointer
    )

    mcp_agent_graph = build_agent_graph(
        checkpointer=selected_checkpointer,
        tools=tools,
    )

    return mcp_agent_graph


def _prepare_invocation_state(state, previous_messages):
    """Prepare a clean current-turn state for graph invocation."""

    invocation_state = dict(state)

    provided_required = invocation_state.get("required_evidence")

    if provided_required is None:
        required_evidence = infer_required_evidence(
            question=invocation_state.get("question", ""),
            intent=invocation_state.get("intent", ""),
        )
    else:
        if not isinstance(provided_required, (list, tuple, set)):
            raise TypeError(
                "required_evidence must be a list, tuple, or set."
            )

        allowed_categories = {"sql", "sop", "rules"}

        required_evidence = list(
            dict.fromkeys(provided_required)
        )

        if not all(
            isinstance(category, str)
            and category in allowed_categories
            for category in required_evidence
        ):
            raise ValueError(
                "required_evidence may contain only: sql, sop, rules."
            )

    invocation_state.update({
        "turn_start_index": len(previous_messages),
        "sql_results": [],
        "sop_context": [],
        "sop_results": [],
        "rule_results": [],
        "required_evidence": required_evidence,
        "validated_evidence": [],
        "validation_attempts": 0,
        "evidence_validation_status": "pending",
        "recovery_instruction": "",
        "answer": "",
        "sources": [],
        "errors": [],
        "response_validation_status": "pending",
        "response_used_fallback": False,
        "response_validation_issues": [],
    })

    return invocation_state


def invoke_agent_graph(state, thread_id=None):
    """Invoke the existing local-tool graph synchronously."""

    if thread_id is None:
        thread_id = f"coldchain-{uuid4().hex}"

    if not isinstance(thread_id, str) or not thread_id.strip():
        raise ValueError("thread_id must be a non-empty string.")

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

    invocation_state = _prepare_invocation_state(
        state,
        previous_messages,
    )

    return agent_graph.invoke(
        invocation_state,
        config={
            "recursion_limit": AGENT_RECURSION_LIMIT,
            "configurable": {
                "thread_id": thread_id,
            },
        },
    )


async def ainvoke_agent_graph(state, thread_id=None):
    """Invoke the MCP-enabled graph asynchronously."""

    if mcp_agent_graph is None:
        raise RuntimeError(
            "MCP agent graph has not been initialized. "
            "Check MCP server connectivity and application startup."
        )

    if thread_id is None:
        thread_id = f"coldchain-{uuid4().hex}"

    if not isinstance(thread_id, str) or not thread_id.strip():
        raise ValueError("thread_id must be a non-empty string.")

    config = {
        "configurable": {
            "thread_id": thread_id,
        }
    }

    snapshot = await mcp_agent_graph.aget_state(config)

    previous_messages = (
        snapshot.values.get("messages", [])
        if snapshot.values
        else []
    )

    invocation_state = _prepare_invocation_state(
        state,
        previous_messages,
    )

    return await mcp_agent_graph.ainvoke(
        invocation_state,
        config={
            "recursion_limit": AGENT_RECURSION_LIMIT,
            "configurable": {
                "thread_id": thread_id,
            },
        },
    )

def infer_required_evidence(
    question: str,
    intent: str = "",
) -> list[str]:
    """
    Infer required evidence categories from positive request instructions.

    Explicitly rejected evidence categories must not be treated
    as requested evidence.
    """

    if not isinstance(question, str):
        raise TypeError("question must be a string.")

    if not isinstance(intent, str):
        raise TypeError("intent must be a string.")

    text = f"{question} {intent}".casefold()

    # Remove explicitly negative instructions before keyword matching.
    inference_text = re.sub(
        r"\b(?:do not|don't|never|without)\b[^.!?;]*",
        " ",
        text,
    )

    sql_indicators = (
        "get_telemetry_overview",
        "get_tier2_escalation_candidates",
        "get_temperature_review_candidates",
        "telemetry data",
        "telemetry records",
        "telemetry overview",
        "shipment records",
        "shipment status",
        "operational data",
        "operational records",
        "latest records",
        "recent records",
        "database records",
        "sql evidence",
        "temperature readings",
        "delay probability",
    )

    sop_indicators = (
        "search_cold_chain_sop",
        "standard operating procedure",
        "official policy",
        "official sop",
        "sop procedures",
        "official procedure",
        "mitigation procedure",
        "diversion procedure",
        "temperature control",
        "cold-chain requirements",
        "cold chain requirements",
        "escalation procedure",
        "search the sop",
        "retrieve the sop",
        "sop search",
        "cold chain incident sop",
    )

    rule_indicators = (
        "evaluate_cold_chain_rules",
        "deterministic rule",
        "deterministic cold-chain rule",
        "deterministic cold chain rule",
        "rule engine",
        "rule evaluation",
        "evaluate the rules",
        "evaluate rules",
        "evaluate the deterministic",
        "apply the rules",
        "rule outcomes",
        "rule results",
        "rule status",
        "triggered rules",
        "cold chain rules",
        "cold-chain rules",
    )

    required = set()

    if any(item in inference_text for item in sql_indicators):
        required.add("sql")

    if (
        re.search(r"\bsop\b", inference_text)
        or any(item in inference_text for item in sop_indicators)
    ):
        required.add("sop")

    if any(item in inference_text for item in rule_indicators):
        required.add("rules")

    return [
        category
        for category in ("sql", "sop", "rules")
        if category in required
    ]

# Preserve the original local graph for regression tests.
agent_graph = build_agent_graph(
    checkpointer=agent_checkpointer
)
