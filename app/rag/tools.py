
from typing import Any

from langchain_core.tools import tool

from app.rag.vector_store import search_vector_store


MAX_SOP_RESULTS = 5

# Provisional threshold based on the five retrieval relevance tests.
MIN_SOP_SIMILARITY = 0.38


@tool
def search_cold_chain_sop(
    query: str,
    limit: int = 3,
) -> list[dict[str, Any]]:
    """Search the official ColdChain-AI Standard Operating Procedure.

    Use this tool when questions involve:
    - Cold-chain temperature limits and breach mitigation.
    - Fresh-perishable cargo handling.
    - Port congestion and shipment diversion procedures.
    - High-risk classification and Tier 2 escalation.
    - Operational policies, thresholds, and prescribed actions.

    Search the SOP before answering policy or procedure questions.
    Do not use this tool to retrieve live shipment telemetry.

    Multiple relevant SOP sections may be returned for combined questions.
    Irrelevant sections are filtered using a minimum similarity score.

    The similarity score measures retrieval relevance, not factual
    confidence or probability.
    """

    if not isinstance(query, str) or not query.strip():
        raise ValueError("Query must be a non-empty string.")

    if isinstance(limit, bool) or not isinstance(limit, int):
        raise ValueError("Limit must be an integer.")

    if not 1 <= limit <= MAX_SOP_RESULTS:
        raise ValueError(
            f"Limit must be between 1 and {MAX_SOP_RESULTS}."
        )

    documents = search_vector_store(
        query=query,
        top_k=limit,
    )

    # Keep only sufficiently relevant SOP sections.
    relevant_documents = [
        document
        for document in documents
        if document.metadata["similarity_score"]
        >= MIN_SOP_SIMILARITY
    ]

    results = []

    for document in relevant_documents:
        metadata = document.metadata

        results.append(
            {
                "source": metadata["source"],
                "document_type": metadata["document_type"],
                "version": metadata["version"],
                "effective_date": metadata["effective_date"],
                "section_number": metadata["section_number"],
                "section_title": metadata["section_title"],
                "similarity_score": round(
                    metadata["similarity_score"],
                    4,
                ),
                "content": document.page_content,
            }
        )

    return results


SOP_TOOLS = [search_cold_chain_sop]
