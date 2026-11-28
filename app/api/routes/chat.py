
import inspect
import logging
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from langchain_core.messages import HumanMessage

from app.agents.graph import ainvoke_agent_graph
from app.schemas.chat import ChatRequest, ChatResponse


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["Chat"])

# Keep this alias for compatibility with existing API tests.
invoke_agent_graph = ainvoke_agent_graph


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    """Submit a question to the ColdChain-AI MCP-backed LangGraph agent."""

    conversation_id = (
        request.conversation_id
        or f"coldchain-{uuid4().hex}"
    )

    message = request.message.strip()

    if not message:
        raise HTTPException(
            status_code=422,
            detail="Message cannot contain only whitespace.",
        )

    initial_state = {
        "question": message,
        "intent": request.intent,
        "messages": [
            HumanMessage(content=message)
        ],
        "sql_results": [],
        "sop_context": [],
        "sop_results": [],
        "rule_results": [],
        "answer": "",
        "sources": [],
        "errors": [],
    }

    try:
        result = invoke_agent_graph(
            initial_state,
            thread_id=conversation_id,
        )

        if inspect.isawaitable(result):
            result = await result

        return ChatResponse(
            conversation_id=conversation_id,
            answer=result.get("answer", ""),
            sql_results=result.get("sql_results", []),
            sop_results=result.get("sop_results", []),
            rule_results=result.get("rule_results", []),
            sources=result.get("sources", []),
            errors=result.get("errors", []),
            evidence_validation_status=result.get(
                "evidence_validation_status", "unknown"
            ),
            response_validation_status=result.get(
                "response_validation_status", "unknown"
            ),
            response_used_fallback=result.get(
                "response_used_fallback", False
            ),
            response_validation_issues=result.get(
                "response_validation_issues", []
            ),
        )

    except Exception:
        logger.exception(
            "ColdChain-AI agent invocation failed."
        )

        raise HTTPException(
            status_code=500,
            detail="The ColdChain-AI agent could not process the request.",
        ) from None
