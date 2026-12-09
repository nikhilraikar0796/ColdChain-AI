
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from jwt.exceptions import PyJWKClientConnectionError

import app.api.auth as auth


@pytest.fixture
def rsa_keys():
    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )
    return private_key, private_key.public_key()


@pytest.fixture
def configured_auth(monkeypatch, rsa_keys):
    private_key, public_key = rsa_keys

    settings = SimpleNamespace(
        keycloak_issuer="http://127.0.0.1:8080/realms/coldchain-ai",
        keycloak_audience="coldchain-api",
        keycloak_jwks_url="http://127.0.0.1:8080/test-jwks",
        keycloak_algorithm="RS256",
    )

    class FakeSigningKey:
        key = public_key

    class FakeJwksClient:
        def get_signing_key_from_jwt(self, token):
            return FakeSigningKey()

    monkeypatch.setattr(
        auth,
        "get_settings",
        lambda: settings,
    )

    monkeypatch.setattr(
        auth,
        "get_jwks_client",
        lambda url: FakeJwksClient(),
    )

    def create_token(overrides=None, signing_key=None):
        now = datetime.now(timezone.utc)

        claims = {
            "iss": settings.keycloak_issuer,
            "sub": "test-user-123",
            "aud": settings.keycloak_audience,
            "azp": "coldchain-frontend",
            "iat": now,
            "exp": now + timedelta(minutes=5),
        }

        if overrides:
            claims.update(overrides)

        return jwt.encode(
            claims,
            signing_key or private_key,
            algorithm="RS256",
        )

    return create_token


def credentials(token):
    return HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials=token,
    )


def test_valid_access_token_returns_verified_claims(configured_auth):
    token = configured_auth()

    claims = auth.get_current_user(credentials(token))

    assert claims["sub"] == "test-user-123"
    assert claims["aud"] == "coldchain-api"
    assert claims["azp"] == "coldchain-frontend"


def test_missing_token_returns_401():
    with pytest.raises(HTTPException) as exc:
        auth.get_current_user(None)

    assert exc.value.status_code == 401
    assert exc.value.headers["WWW-Authenticate"] == "Bearer"


@pytest.mark.parametrize(
    "overrides",
    [
        {"iss": "http://invalid-issuer"},
        {"aud": "invalid-api"},
        {"azp": "another-client"},
        {"sub": ""},
        {"exp": datetime.now(timezone.utc) - timedelta(minutes=5)},
    ],
)
def test_invalid_claims_are_rejected(configured_auth, overrides):
    token = configured_auth(overrides)

    with pytest.raises(HTTPException) as exc:
        auth.get_current_user(credentials(token))

    assert exc.value.status_code == 401


def test_invalid_signature_is_rejected(configured_auth, rsa_keys):
    another_private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )

    token = configured_auth(signing_key=another_private_key)

    with pytest.raises(HTTPException) as exc:
        auth.get_current_user(credentials(token))

    assert exc.value.status_code == 401


def test_malformed_token_is_rejected():
    with pytest.raises(HTTPException) as exc:
        auth.get_current_user(credentials("not-a-valid-jwt"))

    assert exc.value.status_code == 401


def test_keycloak_connection_failure_returns_503(
    monkeypatch,
    configured_auth,
):
    token = configured_auth()

    def failing_jwks_client(url):
        raise PyJWKClientConnectionError(
            "Controlled Keycloak connection failure"
        )

    monkeypatch.setattr(
        auth,
        "get_jwks_client",
        failing_jwks_client,
    )

    with pytest.raises(HTTPException) as exc:
        auth.get_current_user(credentials(token))

    assert exc.value.status_code == 503
