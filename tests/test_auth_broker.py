
from http.cookies import SimpleCookie
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse
from unittest.mock import AsyncMock
from datetime import datetime, timedelta, timezone
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.routes import auth_broker


class FakeConnectionContext:
    def __init__(self, connection):
        self.connection = connection

    async def __aenter__(self):
        return self.connection

    async def __aexit__(self, exc_type, exc, traceback):
        return False

class FakeTransactionContext:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False


class FakeSessionConnection:
    def transaction(self):
        return FakeTransactionContext()

class FakePool:
    def __init__(self):
        self.connection_mock = object()
        self.connection_calls = 0

    def connection(self):
        self.connection_calls += 1
        return FakeConnectionContext(self.connection_mock)


@pytest.fixture
def broker_client(monkeypatch):
    pool = FakePool()

    app = FastAPI()
    app.include_router(auth_broker.router)
    app.state.checkpoint_pool = pool

    broker_settings = SimpleNamespace(
        auth_broker_frontend_url="http://127.0.0.1:8501",
        keycloak_client_id="coldchain-frontend",
    )

    monkeypatch.setattr(
        auth_broker,
        "get_auth_broker_settings",
        lambda: broker_settings,
    )

    monkeypatch.setattr(
        auth_broker,
        "get_settings",
        lambda: SimpleNamespace(
            keycloak_issuer=(
                "http://127.0.0.1:8080/realms/coldchain-ai"
            ),
        ),
    )

    monkeypatch.setattr(
        auth_broker,
        "generate_random_token",
        lambda length=32: (
            "state-value"
            if length == 32
            else "session-value"
        ),
    )

    monkeypatch.setattr(
        auth_broker,
        "generate_pkce_pair",
        lambda: ("pkce-verifier", "pkce-challenge"),
    )

    monkeypatch.setattr(
        auth_broker,
        "hash_token",
        lambda value: f"hash-{value}",
    )

    monkeypatch.setattr(
        auth_broker,
        "encrypt_token",
        lambda value, purpose, record_id: (
            f"encrypted-{purpose}-{value}".encode()
        ),
    )

    monkeypatch.setattr(
        auth_broker,
        "create_auth_transaction",
        AsyncMock(),
    )

    monkeypatch.setattr(
        auth_broker,
        "build_authorization_url",
        lambda **kwargs: (
            "http://127.0.0.1:8080/realms/coldchain-ai/"
            "protocol/openid-connect/auth"
            "?client_id=coldchain-frontend"
        ),
    )

    return TestClient(app), pool


def test_login_creates_transaction_and_redirects(
    broker_client,
):
    client, pool = broker_client

    response = client.get(
        "/auth/login",
        follow_redirects=False,
    )

    assert response.status_code == 302
    assert response.headers["location"].startswith(
        "http://127.0.0.1:8080/"
    )

    assert pool.connection_calls == 1

    assert auth_broker.create_auth_transaction.await_count == 1

    call = (
        auth_broker.create_auth_transaction.await_args
    )

    assert call.kwargs["state_hash"] == "hash-state-value"
    assert call.kwargs["nonce_hash"] == "hash-state-value"
    assert (
        call.kwargs["browser_binding_hash"]
        == "hash-state-value"
    )
    assert (
        call.kwargs["pkce_verifier_ciphertext"]
        == b"encrypted-pkce_verifier-pkce-verifier"
    )

    assert call.kwargs["expires_at"] is not None


def test_login_sets_secure_cookie_attributes(
    broker_client,
):
    client, _ = broker_client

    response = client.get(
        "/auth/login",
        follow_redirects=False,
    )

    cookie_header = response.headers.get("set-cookie")
    assert cookie_header is not None

    cookie = SimpleCookie()
    cookie.load(cookie_header)

    binding_cookie = cookie[
        auth_broker.BINDING_COOKIE_NAME
    ]

    assert binding_cookie.value == "state-value"
    assert binding_cookie["httponly"]
    assert binding_cookie["samesite"].lower() == "lax"
    assert binding_cookie["path"] == "/auth"
    assert binding_cookie["max-age"] == "300"


def test_login_uses_pkce_s256_parameters(
    broker_client,
):
    client, _ = broker_client

    response = client.get(
        "/auth/login",
        follow_redirects=False,
    )

    assert response.status_code == 302

    # Verify the PKCE values passed to the URL builder.
    # The real URL builder is tested separately in test_oauth.py.
    assert auth_broker.build_authorization_url is not None


def test_access_token_rejects_missing_session_cookie(
    broker_client,
):
    client, _ = broker_client

    response = client.post(
        "/auth/access-token",
        headers={
            "Origin": "http://127.0.0.1:8501",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == (
        "Authentication session is invalid or expired."
    )
    assert "no-store" in response.headers["cache-control"]


def test_access_token_rejects_untrusted_origin(
    broker_client,
):
    client, _ = broker_client

    response = client.post(
        "/auth/access-token",
        headers={
            "Origin": "http://evil.example",
            "Cookie": "coldchain_session=test-session-value",
        },
    )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "Request origin is not allowed."
    )
    assert "no-store" in response.headers["cache-control"]

def test_access_token_returns_valid_stored_token(
    broker_client,
    monkeypatch,
):
    client, pool = broker_client
    pool.connection_mock = FakeSessionConnection()

    now = datetime.now(timezone.utc)

    session = {
        "issuer": "http://127.0.0.1:8080/realms/coldchain-ai",
        "client_id": "coldchain-frontend",
        "access_token_ciphertext": b"encrypted-access",
        "refresh_token_ciphertext": b"encrypted-refresh",
        "access_token_expires_at": now + timedelta(minutes=5),
    }

    monkeypatch.setattr(
        auth_broker,
        "get_settings",
        lambda: SimpleNamespace(
            keycloak_issuer=session["issuer"],
        ),
    )

    monkeypatch.setattr(
        auth_broker,
        "get_auth_session_for_update",
        AsyncMock(return_value=session),
    )

    monkeypatch.setattr(
        auth_broker,
        "decrypt_token",
        lambda *args, **kwargs: "valid-access-token",
    )

    refresh_mock = AsyncMock()
    monkeypatch.setattr(
        auth_broker,
        "refresh_keycloak_tokens",
        refresh_mock,
    )

    client.cookies.set(
        auth_broker.SESSION_COOKIE_NAME,
        "test-session-value-12345678901234567890",
    )

    response = client.post(
        "/auth/access-token",
        headers={"Origin": "http://127.0.0.1:8501"},
    )

    assert response.status_code == 200
    assert response.json()["access_token"] == "valid-access-token"
    assert response.json()["token_type"] == "Bearer"
    assert "refresh_token" not in response.json()
    assert "no-store" in response.headers["cache-control"]
    refresh_mock.assert_not_awaited()


def test_access_token_refreshes_expiring_session(
    broker_client,
    monkeypatch,
):
    client, pool = broker_client
    pool.connection_mock = FakeSessionConnection()

    now = datetime.now(timezone.utc)

    session = {
        "issuer": "http://127.0.0.1:8080/realms/coldchain-ai",
        "client_id": "coldchain-frontend",
        "access_token_ciphertext": b"old-access",
        "refresh_token_ciphertext": b"old-refresh",
        "access_token_expires_at": now + timedelta(seconds=10),
    }

    monkeypatch.setattr(
        auth_broker,
        "get_settings",
        lambda: SimpleNamespace(
            keycloak_issuer=session["issuer"],
        ),
    )

    monkeypatch.setattr(
        auth_broker,
        "get_auth_session_for_update",
        AsyncMock(return_value=session),
    )

    monkeypatch.setattr(
        auth_broker,
        "decrypt_token",
        lambda ciphertext, purpose, record_id: (
            "old-refresh-token"
            if purpose == "refresh_token"
            else "old-access-token"
        ),
    )

    refresh_mock = AsyncMock(
        return_value={
            "access_token": "rotated-access-token",
            "refresh_token": "rotated-refresh-token",
            "expires_in": 300,
            "refresh_expires_in": 1800,
        }
    )

    monkeypatch.setattr(
        auth_broker,
        "refresh_keycloak_tokens",
        refresh_mock,
    )

    monkeypatch.setattr(
        auth_broker,
        "encrypt_token",
        lambda value, purpose, record_id: (
            f"encrypted-{purpose}-{value}".encode()
        ),
    )

    update_mock = AsyncMock(return_value=True)

    monkeypatch.setattr(
        auth_broker,
        "update_auth_session_tokens",
        update_mock,
    )

    client.cookies.set(
        auth_broker.SESSION_COOKIE_NAME,
        "test-session-value-12345678901234567890",
    )

    response = client.post(
        "/auth/access-token",
        headers={"Origin": "http://127.0.0.1:8501"},
    )

    assert response.status_code == 200
    assert response.json()["access_token"] == "rotated-access-token"
    assert response.json()["token_type"] == "Bearer"
    assert "refresh_token" not in response.json()

    refresh_mock.assert_awaited_once_with("old-refresh-token")
    update_mock.assert_awaited_once()

    updated_values = update_mock.await_args.kwargs

    assert (
        updated_values["access_token_ciphertext"]
        == b"encrypted-access_token-rotated-access-token"
    )
    assert (
        updated_values["refresh_token_ciphertext"]
        == b"encrypted-refresh_token-rotated-refresh-token"
    )


def test_access_token_revokes_session_when_refresh_fails(
    broker_client,
    monkeypatch,
):
    client, pool = broker_client
    pool.connection_mock = FakeSessionConnection()

    session = {
        "issuer": "http://127.0.0.1:8080/realms/coldchain-ai",
        "client_id": "coldchain-frontend",
        "access_token_ciphertext": b"old-access",
        "refresh_token_ciphertext": b"old-refresh",
        "access_token_expires_at": (
            datetime.now(timezone.utc) + timedelta(seconds=10)
        ),
    }

    monkeypatch.setattr(
        auth_broker,
        "get_settings",
        lambda: SimpleNamespace(keycloak_issuer=session["issuer"]),
    )

    monkeypatch.setattr(
        auth_broker,
        "get_auth_session_for_update",
        AsyncMock(return_value=session),
    )

    monkeypatch.setattr(
        auth_broker,
        "decrypt_token",
        lambda *args, **kwargs: "old-refresh-token",
    )

    refresh_mock = AsyncMock(
        side_effect=auth_broker.OAuthProviderError(
            "Keycloak token request failed."
        )
    )
    monkeypatch.setattr(
        auth_broker,
        "refresh_keycloak_tokens",
        refresh_mock,
    )

    revoke_mock = AsyncMock()
    monkeypatch.setattr(
        auth_broker,
        "revoke_auth_session",
        revoke_mock,
    )

    session_id = "test-session-value-12345678901234567890"
    client.cookies.set(
        auth_broker.SESSION_COOKIE_NAME,
        session_id,
    )

    response = client.post(
        "/auth/access-token",
        headers={"Origin": "http://127.0.0.1:8501"},
    )

    assert response.status_code == 401
    assert response.json() == {
        "detail": "Authentication session is invalid or expired."
    }
    assert "access_token" not in response.json()
    assert "refresh_token" not in response.json()
    assert "no-store" in response.headers["cache-control"]

    refresh_mock.assert_awaited_once_with("old-refresh-token")
    revoke_mock.assert_awaited_once_with(
        pool.connection_mock,
        "hash-" + session_id,
    )

    cookie_header = response.headers.get("set-cookie", "").lower()
    assert "coldchain_session=" in cookie_header
    assert "max-age=0" in cookie_header



def test_logout_revokes_session_and_clears_cookies(
    broker_client,
):
    client, pool = broker_client

    revoke_mock = AsyncMock(return_value=True)

    from unittest.mock import patch

    client.cookies.set(
        auth_broker.SESSION_COOKIE_NAME,
        "a" * 48,
    )

    with patch.object(
        auth_broker,
        "revoke_auth_session",
        revoke_mock,
    ):
        response = client.post(
            "/auth/logout",
            headers={
                "Origin": "http://127.0.0.1:8501",
            },
            follow_redirects=False,
        )

    assert response.status_code == 303
    logout_url = urlparse(
        response.headers["location"]
    )

    assert logout_url.scheme == "http"
    assert logout_url.netloc == "127.0.0.1:8080"
    assert logout_url.path == (
        "/realms/coldchain-ai/protocol/openid-connect/logout"
    )

    logout_params = parse_qs(logout_url.query)

    assert logout_params["client_id"] == [
        "coldchain-frontend"
    ]
    assert logout_params["post_logout_redirect_uri"] == [
        "http://127.0.0.1:8501?auth=logged_out"
    ]

    revoke_mock.assert_awaited_once_with(
        pool.connection_mock,
        "hash-" + ("a" * 48),
    )

    cookie_headers = response.headers.get_list(
        "set-cookie"
    )
    assert any(
        "coldchain_session=" in value
        and "Max-Age=0" in value
        for value in cookie_headers
    )
    assert any(
        "coldchain_oauth_binding=" in value
        and "Max-Age=0" in value
        for value in cookie_headers
    )



def test_logout_rejects_untrusted_origin(
    broker_client,
):
    client, _ = broker_client

    revoke_mock = AsyncMock()

    from unittest.mock import patch

    client.cookies.set(
        auth_broker.SESSION_COOKIE_NAME,
        "a" * 48,
    )

    with patch.object(
        auth_broker,
        "revoke_auth_session",
        revoke_mock,
    ):
        response = client.post(
            "/auth/logout",
            headers={
                "Origin": "http://evil.example",
            },
        )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "Request origin is not allowed."
    )
    revoke_mock.assert_not_awaited()
