import asyncio
import hashlib
import hmac
import secrets
from urllib.parse import urlencode
from typing import Any
import math
import httpx
import jwt
from jwt import PyJWKClient
from jwt.exceptions import PyJWKClientError, PyJWTError
import logging
from app.api.security.token_crypto import (
    TokenEncryptionError,
)
from app.core.config import (
    get_auth_broker_settings,
    get_settings,
)

logger = logging.getLogger(__name__)

class OAuthProviderError(Exception):
    """Raised when the identity provider request fails."""


class OAuthTokenValidationError(Exception):
    """Raised when an ID token fails validation."""


HTTP_TIMEOUT_SECONDS = 10
EXPECTED_ALGORITHM = "RS256"


def generate_random_token(length: int = 32) -> str:
    """Generate a cryptographically secure URL-safe random value."""

    return secrets.token_urlsafe(length)


def hash_token(value: str) -> str:
    """Return a SHA-256 hexadecimal digest."""

    if not isinstance(value, str) or not value:
        raise ValueError("Value to hash must be a non-empty string.")

    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def generate_pkce_pair() -> tuple[str, str]:
    """Generate an RFC 7636 PKCE verifier and S256 challenge."""

    verifier = secrets.token_urlsafe(64)

    challenge = (
        hashlib.sha256(verifier.encode("ascii"))
        .digest()
    )

    import base64

    challenge_encoded = (
        base64.urlsafe_b64encode(challenge)
        .rstrip(b"=")
        .decode("ascii")
    )

    return verifier, challenge_encoded


def _issuer() -> str:
    """Return the configured Keycloak issuer."""

    return get_settings().keycloak_issuer.rstrip("/")


def build_authorization_url(
    *,
    state: str,
    nonce: str,
    code_challenge: str,
) -> str:
    """Build the Keycloak authorization-code authorization URL."""

    broker = get_auth_broker_settings()
    issuer = _issuer()

    parameters = {
        "client_id": broker.keycloak_client_id,
        "response_type": "code",
        "scope": "openid profile email",
        "redirect_uri": broker.auth_broker_redirect_uri,
        "state": state,
        "nonce": nonce,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
    }

    return (
        f"{issuer}/protocol/openid-connect/auth?"
        f"{urlencode(parameters)}"
    )


async def _post_token_request(
    data: dict[str, str],
) -> dict[str, Any]:
    """Send a confidential-client token request to Keycloak."""

    broker = get_auth_broker_settings()
    token_url = f"{_issuer()}/protocol/openid-connect/token"
    response = None

    try:
        async with httpx.AsyncClient(
            timeout=HTTP_TIMEOUT_SECONDS
        ) as client:
            response = await client.post(
                token_url,
                data=data,
                auth=(
                    broker.keycloak_client_id,
                    broker.keycloak_client_secret.get_secret_value(),
                ),
                headers={
                    "Accept": "application/json",
                },
            )

        response.raise_for_status()
        token_data = response.json()

    except httpx.HTTPStatusError as exc:
        status_code = exc.response.status_code
        oauth_error = "unrecognized"

        try:
            error_data = exc.response.json()
            if isinstance(error_data, dict):
                candidate = error_data.get("error")
                allowed_errors = {
                    "invalid_client",
                    "invalid_grant",
                    "unauthorized_client",
                    "invalid_request",
                    "unsupported_grant_type",
                    "invalid_scope",
                    "server_error",
                    "temporarily_unavailable",
                }
                if candidate in allowed_errors:
                    oauth_error = candidate
        except ValueError:
            pass

        logger.warning(
            "Keycloak token endpoint rejected request. "
            "status=%s oauth_error=%s",
            status_code,
            oauth_error,
        )
        raise OAuthProviderError(
            "Keycloak token request failed."
        ) from None

    except httpx.HTTPError as exc:
        logger.warning(
            "Keycloak token endpoint connection failed. "
            "exception_type=%s",
            type(exc).__name__,
        )
        raise OAuthProviderError(
            "Keycloak token request failed."
        ) from None

    except ValueError:
        logger.warning(
            "Keycloak token endpoint returned invalid JSON. "
            "status=%s",
            response.status_code if response is not None else "unknown",
        )
        raise OAuthProviderError(
            "Keycloak returned an invalid token response."
        ) from None

    if not isinstance(token_data, dict):
        raise OAuthProviderError(
            "Keycloak returned an invalid token response."
        )

    return token_data

async def exchange_authorization_code(
    *,
    code: str,
    code_verifier: str,
) -> dict[str, Any]:
    """Exchange an authorization code using PKCE S256."""

    if not code or not code_verifier:
        raise ValueError(
            "Authorization code and PKCE verifier are required."
        )

    broker = get_auth_broker_settings()

    token_data = await _post_token_request(
        {
            "grant_type": "authorization_code",
            "client_id": broker.keycloak_client_id,
            "code": code,
            "redirect_uri": broker.auth_broker_redirect_uri,
            "code_verifier": code_verifier,
        }
    )

    required = (
        "access_token",
        "refresh_token",
        "id_token",
        "expires_in",
    )

    if any(key not in token_data for key in required):
        raise OAuthProviderError(
            "Keycloak token response is incomplete."
        )

    return token_data


async def refresh_keycloak_tokens(
    refresh_token: str,
) -> dict[str, Any]:
    """Request rotated tokens using the stored refresh token."""

    if not isinstance(refresh_token, str) or not refresh_token:
        raise ValueError("Refresh token is required.")

    broker = get_auth_broker_settings()

    token_data = await _post_token_request(
        {
            "grant_type": "refresh_token",
            "client_id": broker.keycloak_client_id,
            "refresh_token": refresh_token,
        }
    )

    access_token = token_data.get("access_token")
    rotated_refresh_token = token_data.get("refresh_token")
    expires_in = token_data.get("expires_in")
    refresh_expires_in = token_data.get("refresh_expires_in")

    valid_access_lifetime = (
        isinstance(expires_in, (int, float))
        and not isinstance(expires_in, bool)
        and math.isfinite(expires_in)
        and expires_in > 0
    )

    valid_refresh_lifetime = (
        isinstance(refresh_expires_in, (int, float))
        and not isinstance(refresh_expires_in, bool)
        and math.isfinite(refresh_expires_in)
        and refresh_expires_in > 0
    )

    if (
        not isinstance(access_token, str)
        or not access_token
        or not isinstance(rotated_refresh_token, str)
        or not rotated_refresh_token
        or not valid_access_lifetime
        or not valid_refresh_lifetime
    ):
        raise OAuthProviderError(
            "Keycloak refresh response is incomplete or invalid."
        )

    return token_data


def _validate_id_token_sync(
    id_token: str,
    expected_nonce_hash: str,
) -> dict[str, Any]:
    """Verify ID-token signature, issuer, audience and nonce."""

    broker = get_auth_broker_settings()
    settings = get_settings()

    try:
        jwks_client = PyJWKClient(
            settings.keycloak_jwks_url,
            cache_jwk_set=True,
            lifespan=300,
            timeout=5,
        )

        signing_key = jwks_client.get_signing_key_from_jwt(
            id_token
        )

        claims = jwt.decode(
            id_token,
            signing_key.key,
            algorithms=[EXPECTED_ALGORITHM],
            audience=broker.keycloak_client_id,
            issuer=settings.keycloak_issuer,
            options={
                "require": [
                    "exp",
                    "iat",
                    "iss",
                    "sub",
                    "aud",
                    "nonce",
                ],
            },
        )

    except (PyJWKClientError, PyJWTError):
        raise OAuthTokenValidationError(
            "Keycloak ID token validation failed."
        ) from None

    subject = claims.get("sub")
    nonce = claims.get("nonce")

    if not isinstance(subject, str) or not subject.strip():
        raise OAuthTokenValidationError(
            "Keycloak ID token identity is invalid."
        )

    audiences = claims.get("aud")
    authorized_party = claims.get("azp")

    if isinstance(audiences, str):
        audience_count = 1
    elif isinstance(audiences, (list, tuple)):
        audience_count = len(audiences)
    else:
        raise OAuthTokenValidationError(
            "Keycloak ID token audience is invalid."
        )

    if (
        authorized_party is not None
        and authorized_party != broker.keycloak_client_id
    ):
        raise OAuthTokenValidationError(
            "Keycloak ID token client is invalid."
        )

    if (
        audience_count > 1
        and authorized_party != broker.keycloak_client_id
    ):
        raise OAuthTokenValidationError(
            "Keycloak ID token authorized party is invalid."
        )

    if not isinstance(nonce, str) or not nonce:
        raise OAuthTokenValidationError(
            "Keycloak ID token nonce is missing."
        )

    actual_nonce_hash = hash_token(nonce)

    if not hmac.compare_digest(
        actual_nonce_hash,
        expected_nonce_hash,
    ):
        raise OAuthTokenValidationError(
            "Keycloak ID token nonce is invalid."
        )

    return claims


async def validate_id_token(
    id_token: str,
    expected_nonce_hash: str,
) -> dict[str, Any]:
    """Validate an ID token without blocking the async event loop."""

    if not id_token or not expected_nonce_hash:
        raise OAuthTokenValidationError(
            "Required ID token validation data is missing."
        )

    return await asyncio.to_thread(
        _validate_id_token_sync,
        id_token,
        expected_nonce_hash,
    )
