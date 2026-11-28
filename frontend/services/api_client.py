
import os
from typing import Any

import requests


API_BASE_URL = os.getenv(
    "COLDCHAIN_API_URL",
    "http://127.0.0.1:8000",
)

REQUEST_TIMEOUT = 60


class APIError(Exception):
    """Raised when the ColdChain-AI backend cannot fulfill a request."""


def get_dashboard_metrics() -> dict[str, Any]:
    """Fetch dashboard metrics from the FastAPI backend."""

    try:
        response = requests.get(
            f"{API_BASE_URL}/api/v1/dashboard",
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        return response.json()

    except requests.RequestException as exc:
        raise APIError(
            "Unable to retrieve dashboard metrics. "
            "Check whether the FastAPI backend is running."
        ) from exc


def send_chat_message(
    message: str,
    conversation_id: str | None = None,
) -> dict[str, Any]:
    """Send a message to the ColdChain-AI agent."""

    payload = {
        "message": message,
    }

    if conversation_id:
        payload["conversation_id"] = conversation_id

    try:
        response = requests.post(
            f"{API_BASE_URL}/api/v1/chat",
            json=payload,
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        return response.json()

    except requests.RequestException as exc:
        raise APIError(
            "Unable to communicate with the AI assistant. "
            "Check whether the FastAPI backend is running."
        ) from exc
