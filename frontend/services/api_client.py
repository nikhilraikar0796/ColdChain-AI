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


def _authorization_headers(access_token: str) -> dict[str, str]:
    """Build the authenticated API request headers."""

    if not isinstance(access_token, str) or not access_token.strip():
        raise APIError("Authentication is required. Please sign in again.")

    return {
        "Authorization": f"Bearer {access_token}",
    }


def get_dashboard_metrics(access_token: str) -> dict[str, Any]:
    """Fetch dashboard metrics using the authenticated user's access token."""

    headers = _authorization_headers(access_token)

    try:
        response = requests.get(
            f"{API_BASE_URL}/api/v1/dashboard",
            headers=headers,
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        return response.json()

    except requests.RequestException as exc:
        raise APIError(
            "Unable to retrieve dashboard metrics. "
            "Check authentication and backend availability."
        ) from exc


def send_chat_message(
    message: str,
    access_token: str,
    conversation_id: str | None = None,
) -> dict[str, Any]:
    """Send an authenticated message to the ColdChain-AI agent."""

    headers = _authorization_headers(access_token)

    payload = {
        "message": message,
    }

    if conversation_id:
        payload["conversation_id"] = conversation_id

    try:
        response = requests.post(
            f"{API_BASE_URL}/api/v1/chat",
            json=payload,
            headers=headers,
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        return response.json()

    except requests.RequestException as exc:
        raise APIError(
            "Unable to communicate with the AI assistant. "
            "Check authentication and backend availability."
        ) from exc


FRONTEND_ORIGIN = os.getenv(
    "COLDCHAIN_FRONTEND_URL",
    "http://127.0.0.1:8501",
)


def get_broker_access_token(session_cookie: str) -> str:
    """Obtain a transient access token using the HttpOnly broker session."""

    if (
        not isinstance(session_cookie, str)
        or not 32 <= len(session_cookie) <= 256
    ):
        raise APIError(
            "Authentication session is missing or invalid. "
            "Please sign in again."
        )

    try:
        response = requests.post(
            f"{API_BASE_URL}/auth/access-token",
            headers={
                "Cookie": f"coldchain_session={session_cookie}",
                "Origin": FRONTEND_ORIGIN,
            },
            timeout=REQUEST_TIMEOUT,
            allow_redirects=False,
        )
        response.raise_for_status()
        payload = response.json()

    except (requests.RequestException, ValueError) as exc:
        raise APIError(
            "Unable to validate your authentication session. "
            "Please sign in again."
        ) from exc

    access_token = (
        payload.get("access_token")
        if isinstance(payload, dict)
        else None
    )

    if (
        not isinstance(access_token, str)
        or not access_token.strip()
    ):
        raise APIError(
            "The authentication service did not return a valid "
            "access token. Please sign in again."
        )

    return access_token
