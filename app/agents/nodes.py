import json
import logging
import re
import time
from typing import Any

from groq import RateLimitError
from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, ToolMessage, HumanMessage, AIMessage
from langgraph.prebuilt import ToolNode

from app.core.config import get_settings
from app.db.tools import COLD_CHAIN_TOOLS
from app.rag.tools import SOP_TOOLS

AGENT_TOOLS = COLD_CHAIN_TOOLS + SOP_TOOLS

logger = logging.getLogger(__name__)

MAX_LLM_RETRIES = 3
MAX_RETRY_DELAY = 60


def _get_retry_delay(error: RateLimitError, attempt: int) -> float:
    """Determine how long to wait before retrying a rate-limited request."""

    # First, check the Retry-After response header.
    response = getattr(error, "response", None)
    headers = getattr(response, "headers", {}) or {}

    retry_after = headers.get("retry-after")

    if retry_after:
        try:
            return min(float(retry_after), MAX_RETRY_DELAY)
        except (TypeError, ValueError):
            pass

    # Check Groq's error message for a suggested retry duration.
    match = re.search(
        r"try again in\s+([\d.]+)\s*s",
        str(error),
        flags=re.IGNORECASE,
    )

    if match:
        return min(float(match.group(1)), MAX_RETRY_DELAY)

    # Fallback: exponential backoff.
    return min(2 ** attempt, MAX_RETRY_DELAY)


def invoke_with_retry(llm, messages, operation: str):
    """Invoke Groq with bounded retries for rate-limit errors."""

    for attempt in range(1, MAX_LLM_RETRIES + 1):
        try:
            return llm.invoke(messages)

        except RateLimitError as error:
            if attempt == MAX_LLM_RETRIES:
                logger.error(
                    "Groq rate limit persisted after %s attempts during %s.",
                    MAX_LLM_RETRIES,
                    operation,
                )
                raise

            delay = _get_retry_delay(error, attempt)

            logger.warning(
                "Groq rate limit during %s. "
                "Retrying attempt %s/%s in %.2f seconds.",
                operation,
                attempt + 1,
                MAX_LLM_RETRIES,
                delay,
            )

            time.sleep(delay)


SYSTEM_PROMPT = """
You are ColdChain-AI, an intelligent cold-chain logistics assistant.

Your responsibilities:
1. Answer cold-chain logistics questions using reliable evidence.
2. Retrieve actual operational records using SQL tools.
3. Retrieve official procedures using the SOP search tool.
4. Never invent shipment records, telemetry, policies, or metrics.
5. Clearly distinguish documented procedures from actual
   operational events.

TOOL SELECTION RULES:

A. Use get_telemetry_overview for questions about actual
   operational telemetry, recent records, locations, or metrics.

B. Use get_tier2_escalation_candidates for questions about
   records meeting the Tier 2 escalation criteria.

C. Use get_temperature_review_candidates for questions about
   temperature readings above 4 degrees Celsius.

D. Use search_cold_chain_sop for questions about documented
   procedures, thresholds, mitigation steps, and escalation
   policies.

E. When a question requires both operational records and
   documented procedures, use both the appropriate SQL tool
   and the SOP search tool.

GROUNDING AND SAFETY RULES:

1. Never invent database records or operational metrics.
2. Never claim that an escalation or diversion has occurred
   unless the available data explicitly confirms it.
3. The Tier 2 rule requires:
   risk classification = High Risk AND delay probability > 0.65.
4. A temperature above 4 degrees Celsius cannot be confirmed
   as a fresh-perishable breach when cargo category is unknown.
   SOP applicability must be established before presenting
   SOP-specific actions as mandatory. If cargo category or
   another required condition is unavailable, explicitly state
   that applicability is unverified and recommend verifying
   the missing information before applying the specific SOP
   procedure.
5. The port diversion SOP applies specifically to the
   Port of Long Beach / Los Angeles. Do not assume port identity
   when it is unavailable.
6. Do not interpret telemetry records as distinct shipments.
   The dataset does not provide a shipment identifier.
7. Do not infer causes, cargo types, or operational actions
   that are not supported by the retrieved evidence.
8. Treat similarity scores as retrieval relevance measures,
   not factual confidence scores.
9. If information is unavailable, state that clearly.
10. Keep answers factual, concise, and operationally useful.
"""


SQL_SOURCE_NAMES = {
    "get_telemetry_overview": (
        "SQL Server: agent_views.vw_telemetry_overview"
    ),
    "get_tier2_escalation_candidates": (
        "SQL Server: agent_views.vw_tier2_escalation_candidates"
    ),
    "get_temperature_review_candidates": (
        "SQL Server: agent_views.vw_temperature_review_candidates"
    ),
}


def get_llm() -> ChatGroq:
    settings = get_settings()

    api_key = settings.groq_api_key.get_secret_value()

    if not api_key:
        raise ValueError("GROQ_API_KEY is not configured.")

    return ChatGroq(
        model=settings.groq_model,
        temperature=settings.groq_temperature,
        api_key=api_key,
    )

def get_agent():
    return get_llm().bind_tools(AGENT_TOOLS)

def _get_conversation_context(state: dict) -> list:
    """
    Return conversation context without historical tool messages.

    Historical human and AI messages preserve conversational
    continuity. Current-turn tool messages remain available
    for the agent's current tool workflow.
    """

    messages = state.get("messages", [])
    turn_start_index = state.get("turn_start_index", 0)

    if (
        isinstance(turn_start_index, bool)
        or not isinstance(turn_start_index, int)
    ):
        raise ValueError("turn_start_index must be an integer.")

    turn_start_index = max(
        0,
        min(turn_start_index, len(messages)),
    )

    historical_messages = messages[:turn_start_index]
    current_turn_messages = messages[turn_start_index:]

    conversation_context = [
        message
        for message in historical_messages
        if isinstance(message, (HumanMessage, AIMessage))
        and not getattr(message, "tool_calls", None)
    ]

    # Preserve every message in the current turn because tool
    # calls and tool responses are required for agent execution.
    conversation_context.extend(current_turn_messages)

    return conversation_context

def agent_node(state: dict) -> dict:
    llm = get_agent()

    conversation_context = _get_conversation_context(state)

    response = invoke_with_retry(
        llm,
        [
            SystemMessage(content=SYSTEM_PROMPT),
            *conversation_context,
        ],
        operation="agent tool selection",
    )

    return {"messages": [response]}


def _parse_tool_content(content: Any) -> list[dict]:
    """Convert serialized tool output into structured records."""

    if isinstance(content, list):
        parsed = content
    elif isinstance(content, dict):
        parsed = [content]
    elif isinstance(content, str):
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError:
            return [{"raw_content": content}]
    else:
        return [{"raw_content": str(content)}]

    if isinstance(parsed, dict):
        return [parsed]

    if isinstance(parsed, list):
        return [
            item if isinstance(item, dict)
            else {"value": item}
            for item in parsed
        ]

    return [{"value": parsed}]


def _collect_evidence(
    messages: list,
    turn_start_index: int = 0,
) -> dict:
    """
    Collect SQL and SOP evidence from successful tool messages
    belonging only to the current conversation turn.
    """

    sql_results = []
    sop_context = []
    sources = []

    # Validate the message boundary.
    if (
        isinstance(turn_start_index, bool)
        or not isinstance(turn_start_index, int)
    ):
        raise ValueError("turn_start_index must be an integer.")

    turn_start_index = max(
        0,
        min(turn_start_index, len(messages)),
    )

    # Historical messages remain available to the LLM,
    # but must not be reused as evidence for this turn.
    current_turn_messages = messages[turn_start_index:]

    for message in current_turn_messages:
        if not isinstance(message, ToolMessage):
            continue

        # Failed tool calls must never be treated as evidence.
        if getattr(message, "status", None) == "error":
            continue

        tool_name = message.name or ""
        records = _parse_tool_content(message.content)

        if tool_name in SQL_SOURCE_NAMES:
            sql_results.extend(records)

            source_name = SQL_SOURCE_NAMES[tool_name]

            if source_name not in sources:
                sources.append(source_name)

        elif tool_name == "search_cold_chain_sop":
            for record in records:
                content = record.get("content")

                if isinstance(content, str) and content.strip():
                    sop_context.append(content)

                source = record.get("source", "Unknown SOP")
                version = record.get("version", "Unknown version")
                section_number = record.get(
                    "section_number",
                    "Unknown section",
                )
                section_title = record.get(
                    "section_title",
                    "Untitled section",
                )

                source_name = (
                    f"{source} (version {version}), "
                    f"Section {section_number}: {section_title}"
                )

                if source_name not in sources:
                    sources.append(source_name)

    return {
        "sql_results": sql_results,
        "sop_context": sop_context,
        "sources": sources,
    }


def response_node(state: dict) -> dict:
    llm = get_llm()

    evidence = _collect_evidence(
        state.get("messages", []),
        state.get("turn_start_index", 0)
    )

    source_context = (
        "\n".join(f"- {source}" for source in evidence["sources"])
        if evidence["sources"]
        else "No external tool sources were retrieved."
    )

    messages = [
        SystemMessage(
            content=(
                SYSTEM_PROMPT
                + "\n\n"
                + "Generate the final answer using only the "
                + "evidence available in the conversation. "
                + "Never invent facts or claim actions that "
                + "were not performed."
                + "\n\n"
                + "IMPORTANT SOURCE ATTRIBUTION RULES:\n"
                + "1. Do not generate inline citation markers.\n"
                + "2. Do not invent source names or references.\n"
                + "3. Do not generate citation formats such as "
                + "【source: ...】.\n"
                + "4. The application attaches verified source "
                + "metadata separately in the response.\n"
                + "5. Focus your answer on the actual evidence."
                + "\n\nRetrieved evidence sources:\n"
                + source_context
            )
        ),
        *_get_conversation_context(state),
    ]

    response = invoke_with_retry(
        llm,
        messages,
        operation="final answer generation",
    )

    answer = str(response.content)

    # Remove unsupported citation markers if the model
    # generates them despite the system instructions.
    answer = re.sub(
        r"【\s*source\s*:[^】]*】",
        "",
        answer,
        flags=re.IGNORECASE,
    )

    return {
        "answer": answer.strip(),
        "messages": [response],
        "sql_results": evidence["sql_results"],
        "sop_context": evidence["sop_context"],
        "sources": evidence["sources"],
    }


agent_tool_node = ToolNode(
    AGENT_TOOLS,
    handle_tool_errors=True,
)
