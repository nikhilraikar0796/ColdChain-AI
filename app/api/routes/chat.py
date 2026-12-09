
import inspect
import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from langchain_core.messages import HumanMessage

from app.agents.graph import ainvoke_agent_graph
from app.api.auth import get_current_user
from app.api.repositories.conversations import (
    ConversationNotFoundError,
    create_conversation,
    get_owned_conversation,
)
from app.schemas.chat import ChatRequest, ChatResponse


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["Chat"])

# Keep this alias for compatibility with existing API tests.
invoke_agent_graph = ainvoke_agent_graph


@router.post("/chat", response_model=ChatResponse)
async def chat(
    request: Request,
    chat_request: ChatRequest,
    current_user: dict = Depends(get_current_user),
) -> ChatResponse:
    """Submit an authenticated question to the ColdChain-AI agent."""

    message = chat_request.message.strip()

    if not message:
        raise HTTPException(
            status_code=422,
            detail="Message cannot contain only whitespace.",
        )

    issuer = current_user["iss"]
    subject = current_user["sub"]

    try:
        async with request.app.state.checkpoint_pool.connection() as connection:
            if chat_request.conversation_id is None:
                conversation_id, thread_id = await create_conversation(
                    connection,
                    issuer,
                    subject,
                )
            else:
                conversation_id = chat_request.conversation_id

                thread_id = await get_owned_conversation(
                    connection,
                    issuer,
                    subject,
                    conversation_id,
                )

    except ConversationNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        ) from None

    except Exception:
        logger.exception("Conversation ownership lookup failed.")

        raise HTTPException(
            status_code=500,
            detail="The conversation could not be accessed.",
        ) from None

    initial_state = {
        "question": message,
        "intent": chat_request.intent,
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
            thread_id=str(thread_id),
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
