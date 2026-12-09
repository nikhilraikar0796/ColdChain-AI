import requests
import pytest

from frontend.services import api_client


ACCESS_TOKEN = "test-access-token"


class MockResponse:
    def __init__(self, payload=None, error=None):
        self.payload = payload or {}
        self.error = error

    def raise_for_status(self):
        if self.error:
            raise self.error

    def json(self):
        return self.payload


def test_dashboard_request_includes_bearer_token(monkeypatch):
    captured = {}

    def mock_get(url, **kwargs):
        captured["url"] = url
        captured.update(kwargs)
        return MockResponse({"summary": {"total_records": 100}})

    monkeypatch.setattr(api_client.requests, "get", mock_get)

    result = api_client.get_dashboard_metrics(ACCESS_TOKEN)

    assert result == {"summary": {"total_records": 100}}
    assert captured["headers"]["Authorization"] == (
        f"Bearer {ACCESS_TOKEN}"
    )
    assert captured["timeout"] == api_client.REQUEST_TIMEOUT
    assert captured["url"].endswith("/api/v1/dashboard")


def test_chat_request_includes_bearer_token(monkeypatch):
    captured = {}

    def mock_post(url, **kwargs):
        captured["url"] = url
        captured.update(kwargs)
        return MockResponse(
            {
                "answer": "Test response",
                "conversation_id": "test-conversation",
            }
        )

    monkeypatch.setattr(api_client.requests, "post", mock_post)

    result = api_client.send_chat_message(
        message="Test message",
        access_token=ACCESS_TOKEN,
        conversation_id="test-conversation",
    )

    assert result["answer"] == "Test response"
    assert captured["headers"]["Authorization"] == (
        f"Bearer {ACCESS_TOKEN}"
    )
    assert captured["json"]["message"] == "Test message"
    assert captured["json"]["conversation_id"] == "test-conversation"
    assert captured["url"].endswith("/api/v1/chat")


def test_chat_request_without_conversation_id(monkeypatch):
    captured = {}

    def mock_post(url, **kwargs):
        captured.update(kwargs)
        return MockResponse({"answer": "Test response"})

    monkeypatch.setattr(api_client.requests, "post", mock_post)

    api_client.send_chat_message(
        message="New conversation",
        access_token=ACCESS_TOKEN,
    )

    assert captured["json"] == {
        "message": "New conversation",
    }


@pytest.mark.parametrize(
    "token",
    ["", " ", None],
)
def test_missing_access_token_is_rejected(token):
    with pytest.raises(api_client.APIError) as exc_info:
        api_client.get_dashboard_metrics(token)

    assert "Authentication is required" in str(exc_info.value)
    assert ACCESS_TOKEN not in str(exc_info.value)


def test_chat_request_rejects_missing_access_token():
    with pytest.raises(api_client.APIError) as exc_info:
        api_client.send_chat_message(
            message="Test message",
            access_token="",
        )

    assert "Authentication is required" in str(exc_info.value)


def test_dashboard_http_error_is_sanitized(monkeypatch):
    def mock_get(url, **kwargs):
        raise requests.HTTPError("Internal server error")

    monkeypatch.setattr(api_client.requests, "get", mock_get)

    with pytest.raises(api_client.APIError) as exc_info:
        api_client.get_dashboard_metrics(ACCESS_TOKEN)

    assert "Unable to retrieve dashboard metrics" in str(exc_info.value)
    assert ACCESS_TOKEN not in str(exc_info.value)


def test_chat_http_error_is_sanitized(monkeypatch):
    def mock_post(url, **kwargs):
        raise requests.HTTPError("Internal server error")

    monkeypatch.setattr(api_client.requests, "post", mock_post)

    with pytest.raises(api_client.APIError) as exc_info:
        api_client.send_chat_message(
            message="Test message",
            access_token=ACCESS_TOKEN,
        )

    assert "Unable to communicate with the AI assistant" in str(
        exc_info.value
    )
    assert ACCESS_TOKEN not in str(exc_info.value)



def test_broker_access_token_request_includes_session_cookie_and_origin(
    monkeypatch,
):
    captured = {}

    def mock_post(url, **kwargs):
        captured["url"] = url
        captured.update(kwargs)
        return MockResponse({"access_token": ACCESS_TOKEN})

    monkeypatch.setattr(api_client.requests, "post", mock_post)

    session_cookie = "a" * 48
    result = api_client.get_broker_access_token(session_cookie)

    assert result == ACCESS_TOKEN
    assert captured["url"].endswith("/auth/access-token")
    assert captured["headers"]["Cookie"] == (
        f"coldchain_session={session_cookie}"
    )
    assert captured["headers"]["Origin"] == api_client.FRONTEND_ORIGIN
    assert captured["timeout"] == api_client.REQUEST_TIMEOUT
    assert captured["allow_redirects"] is False


@pytest.mark.parametrize(
    "session_cookie",
    ["", "short", None, " "],
)
def test_broker_access_token_rejects_invalid_session_cookie(
    session_cookie,
):
    with pytest.raises(api_client.APIError) as exc_info:
        api_client.get_broker_access_token(session_cookie)

    assert "missing or invalid" in str(exc_info.value)


def test_broker_access_token_sanitizes_http_error(monkeypatch):
    session_cookie = "sensitive-session-cookie-" + ("a" * 32)

    def mock_post(url, **kwargs):
        raise requests.HTTPError(
            f"Request failed with cookie {session_cookie}"
        )

    monkeypatch.setattr(api_client.requests, "post", mock_post)

    with pytest.raises(api_client.APIError) as exc_info:
        api_client.get_broker_access_token(session_cookie)

    assert "Unable to validate your authentication session" in (
        str(exc_info.value)
    )
    assert session_cookie not in str(exc_info.value)


def test_broker_access_token_rejects_missing_token(monkeypatch):
    def mock_post(url, **kwargs):
        return MockResponse({"unexpected": "payload"})

    monkeypatch.setattr(api_client.requests, "post", mock_post)

    with pytest.raises(api_client.APIError) as exc_info:
        api_client.get_broker_access_token("a" * 48)

    assert "did not return a valid access token" in str(exc_info.value)


def test_broker_access_token_rejects_empty_token(monkeypatch):
    def mock_post(url, **kwargs):
        return MockResponse({"access_token": " "})

    monkeypatch.setattr(api_client.requests, "post", mock_post)

    with pytest.raises(api_client.APIError) as exc_info:
        api_client.get_broker_access_token("a" * 48)

    assert "did not return a valid access token" in str(exc_info.value)


def test_broker_access_token_sanitizes_invalid_json(monkeypatch):
    class InvalidJSONResponse:
        def raise_for_status(self):
            pass

        def json(self):
            raise ValueError("Invalid JSON response")

    monkeypatch.setattr(
        api_client.requests,
        "post",
        lambda url, **kwargs: InvalidJSONResponse(),
    )

    with pytest.raises(api_client.APIError) as exc_info:
        api_client.get_broker_access_token("a" * 48)

    assert "Unable to validate your authentication session" in (
        str(exc_info.value)
    )
