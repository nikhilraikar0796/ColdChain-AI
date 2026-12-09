
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

import app.api.security.oauth as oauth


@pytest.fixture
def configured_id_token_validation(monkeypatch):
    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )
    public_key = private_key.public_key()

    issuer = "http://127.0.0.1:8080/realms/coldchain-ai"
    client_id = "coldchain-frontend"
    nonce = "test-oidc-nonce"

    settings = SimpleNamespace(
        keycloak_issuer=issuer,
        keycloak_jwks_url="http://127.0.0.1:8080/test-jwks",
    )

    broker = SimpleNamespace(
        keycloak_client_id=client_id,
    )

    class FakeSigningKey:
        key = public_key

    class FakeJwksClient:
        def __init__(self, *args, **kwargs):
            pass

        def get_signing_key_from_jwt(self, token):
            return FakeSigningKey()

    monkeypatch.setattr(
        oauth,
        "get_settings",
        lambda: settings,
    )
    monkeypatch.setattr(
        oauth,
        "get_auth_broker_settings",
        lambda: broker,
    )
    monkeypatch.setattr(
        oauth,
        "PyJWKClient",
        FakeJwksClient,
    )

    def create_token(overrides=None, signing_key=None):
        now = datetime.now(timezone.utc)

        claims = {
            "iss": issuer,
            "sub": "test-user-123",
            "aud": client_id,
            "azp": client_id,
            "iat": now,
            "exp": now + timedelta(minutes=5),
            "nonce": nonce,
        }

        if overrides:
            claims.update(overrides)

        return jwt.encode(
            claims,
            signing_key or private_key,
            algorithm="RS256",
        )

    return {
        "create_token": create_token,
        "expected_nonce_hash": oauth.hash_token(nonce),
        "private_key": private_key,
        "client_id": client_id,
    }


def test_valid_id_token_returns_verified_claims(
    configured_id_token_validation,
):
    context = configured_id_token_validation

    token = context["create_token"]()

    claims = oauth._validate_id_token_sync(
        token,
        context["expected_nonce_hash"],
    )

    assert claims["sub"] == "test-user-123"
    assert claims["aud"] == context["client_id"]
    assert claims["azp"] == context["client_id"]


def test_id_token_rejects_invalid_signature(
    configured_id_token_validation,
):
    context = configured_id_token_validation

    another_private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )

    token = context["create_token"](
        signing_key=another_private_key,
    )

    with pytest.raises(oauth.OAuthTokenValidationError):
        oauth._validate_id_token_sync(
            token,
            context["expected_nonce_hash"],
        )


def test_id_token_rejects_invalid_authorized_party(
    configured_id_token_validation,
):
    context = configured_id_token_validation

    token = context["create_token"](
        overrides={"azp": "another-client"},
    )

    with pytest.raises(oauth.OAuthTokenValidationError):
        oauth._validate_id_token_sync(
            token,
            context["expected_nonce_hash"],
        )


def test_id_token_rejects_nonce_mismatch(
    configured_id_token_validation,
):
    context = configured_id_token_validation

    token = context["create_token"]()

    with pytest.raises(oauth.OAuthTokenValidationError):
        oauth._validate_id_token_sync(
            token,
            oauth.hash_token("different-nonce"),
        )


def test_id_token_rejects_invalid_audience(
    configured_id_token_validation,
):
    context = configured_id_token_validation

    token = context["create_token"](
        overrides={"aud": "another-client"},
    )

    with pytest.raises(oauth.OAuthTokenValidationError):
        oauth._validate_id_token_sync(
            token,
            context["expected_nonce_hash"],
        )
