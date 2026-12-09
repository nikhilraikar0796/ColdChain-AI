
import base64
import hashlib
from unittest.mock import AsyncMock, MagicMock, patch
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from app.api.security.oauth import (
    OAuthProviderError,
    OAuthTokenValidationError,
    build_authorization_url,
    exchange_authorization_code,
    generate_pkce_pair,
    generate_random_token,
    hash_token,
    refresh_keycloak_tokens,
    validate_id_token,
)


def test_generate_random_token_returns_secure_urlsafe_value():
    first = generate_random_token()
    second = generate_random_token()

    assert isinstance(first, str)
    assert len(first) > 30
    assert first != second


def test_hash_token_returns_sha256_digest():
    result = hash_token("coldchain-test")

    expected = hashlib.sha256(
        b"coldchain-test"
    ).hexdigest()

    assert result == expected
    assert len(result) == 64


def test_hash_token_rejects_empty_values():
    with pytest.raises(ValueError):
        hash_token("")


def test_generate_pkce_pair_uses_s256():
    verifier, challenge = generate_pkce_pair()

    expected = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode("ascii")).digest()
    ).rstrip(b"=").decode("ascii")

    assert 43 <= len(verifier) <= 128
    assert challenge == expected
    assert len(challenge) == 43


def test_build_authorization_url_contains_required_parameters():
    url = build_authorization_url(
        state="test-state",
        nonce="test-nonce",
        code_challenge="test-challenge",
    )

    parsed = urlparse(url)
    parameters = parse_qs(parsed.query)

    assert parsed.scheme == "http"
    assert parsed.netloc == "127.0.0.1:8080"
    assert parsed.path.endswith(
        "/protocol/openid-connect/auth"
    )
    assert parameters["client_id"] == ["coldchain-frontend"]
    assert parameters["response_type"] == ["code"]
    assert parameters["state"] == ["test-state"]
    assert parameters["nonce"] == ["test-nonce"]
    assert parameters["code_challenge"] == ["test-challenge"]
    assert parameters["code_challenge_method"] == ["S256"]
    assert parameters["scope"] == ["openid profile email"]


@pytest.mark.anyio
async def test_exchange_authorization_code_returns_token_response():
    expected = {
        "access_token": "access-test",
        "refresh_token": "refresh-test",
        "id_token": "id-test",
        "expires_in": 300,
    }

    with patch(
        "app.api.security.oauth._post_token_request",
        new_callable=AsyncMock,
        return_value=expected,
    ) as mocked_request:
        result = await exchange_authorization_code(
            code="authorization-code",
            code_verifier="pkce-verifier",
        )

    assert result == expected

    mocked_request.assert_awaited_once_with(
        {
            "grant_type": "authorization_code",
            "client_id": "coldchain-frontend",
            "code": "authorization-code",
            "redirect_uri": "http://127.0.0.1:8000/auth/callback",
            "code_verifier": "pkce-verifier",
        }
    )


@pytest.mark.anyio
async def test_exchange_authorization_code_rejects_incomplete_response():
    with patch(
        "app.api.security.oauth._post_token_request",
        new_callable=AsyncMock,
        return_value={"access_token": "access-test"},
    ):
        with pytest.raises(OAuthProviderError):
            await exchange_authorization_code(
                code="authorization-code",
                code_verifier="pkce-verifier",
            )


@pytest.mark.anyio
async def test_exchange_authorization_code_rejects_missing_inputs():
    with pytest.raises(ValueError):
        await exchange_authorization_code(
            code="",
            code_verifier="pkce-verifier",
        )


@pytest.mark.anyio
async def test_refresh_keycloak_tokens_returns_rotated_tokens():
    expected = {
        "access_token": "new-access",
        "refresh_token": "new-refresh",
        "expires_in": 300,
        "refresh_expires_in": 1800,
    }

    with patch(
        "app.api.security.oauth._post_token_request",
        new_callable=AsyncMock,
        return_value=expected,
    ) as mocked_request:
        result = await refresh_keycloak_tokens("old-refresh")

    assert result == expected

    mocked_request.assert_awaited_once_with(
        {
            "grant_type": "refresh_token",
            "client_id": "coldchain-frontend",
            "refresh_token": "old-refresh",
        }
    )


@pytest.mark.anyio
async def test_refresh_keycloak_tokens_rejects_incomplete_response():
    with patch(
        "app.api.security.oauth._post_token_request",
        new_callable=AsyncMock,
        return_value={"access_token": "new-access"},
    ):
        with pytest.raises(OAuthProviderError):
            await refresh_keycloak_tokens("old-refresh")


@pytest.mark.anyio
async def test_refresh_keycloak_tokens_rejects_missing_refresh_token():
    with pytest.raises(ValueError):
        await refresh_keycloak_tokens("")


@pytest.mark.anyio
async def test_validate_id_token_rejects_missing_validation_data():
    with pytest.raises(OAuthTokenValidationError):
        await validate_id_token("", "nonce-hash")

    with pytest.raises(OAuthTokenValidationError):
        await validate_id_token("id-token", "")


@pytest.mark.anyio
async def test_validate_id_token_runs_sync_validation():
    expected_claims = {
        "sub": "test-subject",
        "iss": "test-issuer",
    }

    with patch(
        "app.api.security.oauth._validate_id_token_sync",
        return_value=expected_claims,
    ) as mocked_validation:
        result = await validate_id_token(
            "test-id-token",
            "expected-nonce-hash",
        )

    assert result == expected_claims
    mocked_validation.assert_called_once_with(
        "test-id-token",
        "expected-nonce-hash",
    )



@pytest.mark.anyio
@pytest.mark.parametrize(
    ("field", "invalid_value"),
    [
        ("expires_in", 0),
        ("expires_in", -10),
        ("expires_in", float("inf")),
        ("expires_in", True),
        ("refresh_expires_in", 0),
        ("refresh_expires_in", -10),
        ("refresh_expires_in", float("inf")),
        ("refresh_expires_in", True),
        ("refresh_expires_in", None),
    ],
)
async def test_refresh_keycloak_tokens_rejects_invalid_lifetimes(
    field,
    invalid_value,
):
    token_data = {
        "access_token": "new-access",
        "refresh_token": "new-refresh",
        "expires_in": 300,
        "refresh_expires_in": 1800,
    }

    token_data[field] = invalid_value

    with patch(
        "app.api.security.oauth._post_token_request",
        new_callable=AsyncMock,
        return_value=token_data,
    ):
        with pytest.raises(OAuthProviderError):
            await refresh_keycloak_tokens("old-refresh")
