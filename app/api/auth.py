
from functools import lru_cache
from typing import Any

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
)
from jwt import PyJWTError
from jwt.exceptions import (
    PyJWKClientConnectionError,
    PyJWKClientError,
)

from app.core.config import get_settings


EXPECTED_ALGORITHM = "RS256"
EXPECTED_AUTHORIZED_PARTY = "coldchain-frontend"
JWKS_TIMEOUT_SECONDS = 5
JWKS_CACHE_LIFESPAN_SECONDS = 300

bearer_scheme = HTTPBearer(auto_error=False)


@lru_cache(maxsize=1)
def get_jwks_client(jwks_url: str) -> jwt.PyJWKClient:
    """Create a cached Keycloak JWKS client."""

    return jwt.PyJWKClient(
        jwks_url,
        cache_jwk_set=True,
        lifespan=JWKS_CACHE_LIFESPAN_SECONDS,
        timeout=JWKS_TIMEOUT_SECONDS,
    )


def _unauthorized() -> HTTPException:
    """Return a consistent authentication failure response."""

    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or missing authentication credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        bearer_scheme
    ),
) -> dict[str, Any]:
    """
    Validate a Keycloak access token and return its verified claims.

    Required validation:
    - Bearer authentication
    - RS256 signature
    - Keycloak issuer
    - coldchain-api audience
    - Token expiration
    - Required identity claims
    - Authorized party restricted to coldchain-frontend
    """

    if credentials is None:
        raise _unauthorized()

    if credentials.scheme.lower() != "bearer":
        raise _unauthorized()

    token = credentials.credentials

    if not token:
        raise _unauthorized()

    settings = get_settings()

    # Prevent accidental use of a weaker or unexpected algorithm.
    if settings.keycloak_algorithm != EXPECTED_ALGORITHM:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication configuration is invalid.",
        )

    try:
        jwks_client = get_jwks_client(
            settings.keycloak_jwks_url
        )

        signing_key = jwks_client.get_signing_key_from_jwt(
            token
        )

        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=[EXPECTED_ALGORITHM],
            audience=settings.keycloak_audience,
            issuer=settings.keycloak_issuer,
            options={
                "require": [
                    "exp",
                    "iss",
                    "sub",
                    "aud",
                ]
            },
        )

    except PyJWKClientConnectionError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is temporarily unavailable.",
        ) from None

    except (PyJWKClientError, PyJWTError):
        raise _unauthorized() from None

    # Validate the identity claims after cryptographic verification.
    subject = claims.get("sub")

    if not isinstance(subject, str) or not subject.strip():
        raise _unauthorized()

    if claims.get("azp") != EXPECTED_AUTHORIZED_PARTY:
        raise _unauthorized()

    return claims
