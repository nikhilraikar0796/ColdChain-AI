
from typing import Any

from pydantic import BaseModel, Field, ConfigDict


class ChatRequest(BaseModel):
    """Request schema for a ColdChain-AI conversation."""

    model_config = ConfigDict(extra="forbid")

    message: str = Field(
        min_length=1,
        max_length=4000,
        description="User's question or instruction.",
    )

    conversation_id: str | None = Field(
        default=None,
        min_length=1,
        max_length=128,
        description="Existing conversation identifier.",
    )

    intent: str = Field(
        default="",
        max_length=500,
        description="Optional intent context.",
    )


class ChatResponse(BaseModel):
    """Response schema for a ColdChain-AI conversation."""

    conversation_id: str
    answer: str

    sql_results: list[dict[str, Any]] = Field(default_factory=list)
    sop_results: list[dict[str, Any]] = Field(default_factory=list)
    rule_results: list[dict[str, Any]] = Field(default_factory=list)

    sources: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)

    evidence_validation_status: str
    response_validation_status: str
    response_used_fallback: bool
    response_validation_issues: list[str] = Field(default_factory=list)
