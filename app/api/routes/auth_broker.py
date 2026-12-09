import logging
import math
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode, urlsplit

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, RedirectResponse

from app.api.repositories.auth import (
    consume_auth_transaction,
    create_auth_session,
    create_auth_transaction,
    get_auth_session_for_update,
    revoke_auth_session,
    update_auth_session_tokens,
)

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

from app.api.security.token_crypto import (
    TokenEncryptionError,
    decrypt_token,
    encrypt_token,
)

from app.core.config import (
    get_auth_broker_settings,
    get_settings,
)

ACCESS_TOKEN_REFRESH_LEEWAY_SECONDS = 60

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/auth",
    tags=["Authentication Broker"],
)

SESSION_COOKIE_NAME = "coldchain_session"
BINDING_COOKIE_NAME = "coldchain_oauth_binding"

OAUTH_TRANSACTION_TTL_SECONDS = 300


def _frontend_redirect(status: str) -> RedirectResponse:
    """Redirect to the fixed, validated Streamlit frontend URL."""

    frontend_url = get_auth_broker_settings().auth_broker_frontend_url

    return RedirectResponse(
        url=f"{frontend_url}?{urlencode({'auth': status})}",
        status_code=303,
    )


def _valid_positive_number(value: object) -> bool:
    """Check that a token lifetime is a finite positive number."""

    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and value > 0
    )


@router.get("/login")
async def login(request: Request):
    """Start the Keycloak authorization-code flow with PKCE S256."""

    pool = request.app.state.checkpoint_pool

    state = generate_random_token(32)
    nonce = generate_random_token(32)
    browser_binding = generate_random_token(32)

    verifier, challenge = generate_pkce_pair()

    state_hash = hash_token(state)
    nonce_hash = hash_token(nonce)
    browser_binding_hash = hash_token(browser_binding)

    expires_at = (
        datetime.now(timezone.utc)
        + timedelta(seconds=OAUTH_TRANSACTION_TTL_SECONDS)
    )

    encrypted_verifier = encrypt_token(
        verifier,
        purpose="pkce_verifier",
        record_id=state_hash,
    )

    async with pool.connection() as connection:
        await create_auth_transaction(
            connection,
            state_hash=state_hash,
            nonce_hash=nonce_hash,
            browser_binding_hash=browser_binding_hash,
            pkce_verifier_ciphertext=encrypted_verifier,
            expires_at=expires_at,
        )

    authorization_url = build_authorization_url(
        state=state,
        nonce=nonce,
        code_challenge=challenge,
    )

    response = RedirectResponse(
        url=authorization_url,
        status_code=302,
    )

    response.set_cookie(
        key=BINDING_COOKIE_NAME,
        value=browser_binding,
        max_age=OAUTH_TRANSACTION_TTL_SECONDS,
        httponly=True,
        secure=False,
        samesite="lax",
        path="/auth",
    )

    return response


@router.get("/callback")
async def callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
):
    """Validate the OAuth callback and establish an encrypted session."""

    broker = get_auth_broker_settings()
    settings = get_settings()

    binding_cookie = request.cookies.get(BINDING_COOKIE_NAME)

    if error or not code or not state or not binding_cookie:
        response = _frontend_redirect("error")
        response.delete_cookie(
            key=BINDING_COOKIE_NAME,
            path="/auth",
        )
        return response

    state_hash = hash_token(state)
    browser_binding_hash = hash_token(binding_cookie)

    pool = request.app.state.checkpoint_pool

    stage = "consume_transaction"

    try:
        # Consume state exactly once and verify browser binding.
        stage = "consume_transaction"

        async with pool.connection() as connection:
            transaction = await consume_auth_transaction(
                connection,
                state_hash=state_hash,
                browser_binding_hash=browser_binding_hash,
            )

        if transaction is None:
            raise OAuthTokenValidationError(
                "OAuth transaction is invalid."
            )

        # Recover the original PKCE verifier.
        stage = "decrypt_pkce_verifier"

        verifier = decrypt_token(
            transaction["pkce_verifier_ciphertext"],
            purpose="pkce_verifier",
            record_id=state_hash,
        )

        # Exchange the authorization code.
        stage = "exchange_authorization_code"

        token_data = await exchange_authorization_code(
            code=code,
            code_verifier=verifier,
        )

        # Validate the token response.
        stage = "validate_token_response"

        access_token = token_data["access_token"]
        refresh_token = token_data["refresh_token"]
        id_token = token_data["id_token"]

        expires_in = token_data["expires_in"]
        refresh_expires_in = token_data.get(
            "refresh_expires_in"
        )

        if (
            not isinstance(access_token, str)
            or not access_token
            or not isinstance(refresh_token, str)
            or not refresh_token
            or not isinstance(id_token, str)
            or not id_token
            or not _valid_positive_number(expires_in)
            or not _valid_positive_number(refresh_expires_in)
        ):
            raise OAuthProviderError(
                "Keycloak returned invalid token data."
            )

        # Validate the ID token's signature and OIDC claims.
        stage = "validate_id_token"

        claims = await validate_id_token(
            id_token,
            transaction["nonce_hash"].strip(),
        )

        # Validate the issuer.
        stage = "validate_issuer"

        issuer = claims["iss"]
        subject = claims["sub"]

        if issuer != settings.keycloak_issuer:
            raise OAuthTokenValidationError(
                "Keycloak issuer is invalid."
            )

        # Generate an opaque browser session identifier.
        stage = "encrypt_tokens"

        session_id = generate_random_token(48)
        session_id_hash = hash_token(session_id)

        now = datetime.now(timezone.utc)

        access_expiry = now + timedelta(
            seconds=expires_in
        )

        refresh_expiry = now + timedelta(
            seconds=refresh_expires_in
        )

        encrypted_access_token = encrypt_token(
            access_token,
            purpose="access_token",
            record_id=session_id_hash,
        )

        encrypted_refresh_token = encrypt_token(
            refresh_token,
            purpose="refresh_token",
            record_id=session_id_hash,
        )

        # Persist encrypted tokens; never expose refresh token.
        stage = "persist_auth_session"

        async with pool.connection() as connection:
            await create_auth_session(
                connection,
                session_id_hash=session_id_hash,
                issuer=issuer,
                subject=subject,
                client_id=broker.keycloak_client_id,
                access_token_ciphertext=encrypted_access_token,
                refresh_token_ciphertext=encrypted_refresh_token,
                access_token_expires_at=access_expiry,
                refresh_token_expires_at=refresh_expiry,
            )

        response = _frontend_redirect("success")

        response.set_cookie(
            key=SESSION_COOKIE_NAME,
            value=session_id,
            max_age=int(refresh_expires_in),
            httponly=True,
            secure=False,
            samesite="lax",
            path="/",
        )

        response.delete_cookie(
            key=BINDING_COOKIE_NAME,
            path="/auth",
        )

        return response

    except (
        OAuthProviderError,
        OAuthTokenValidationError,
        TokenEncryptionError,
        KeyError,
        TypeError,
        ValueError,
    ) as exc:
        logger.warning(
            "Authentication callback rejected. "
            "stage=%s exception_type=%s",
            stage,
            type(exc).__name__,
        )

    except Exception:
        logger.exception(
            "Authentication callback processing failed. "
            "stage=%s",
            stage,
        )

    response = _frontend_redirect("error")

    response.delete_cookie(
        key=BINDING_COOKIE_NAME,
        path="/auth",
    )

    return response


def _access_token_response(
    payload: dict,
    status_code: int = 200,
) -> JSONResponse:
    """Return authentication data without allowing browser caching."""

    return JSONResponse(
        content=payload,
        status_code=status_code,
        headers={
            "Cache-Control": "no-store, max-age=0",
            "Pragma": "no-cache",
            "Expires": "0",
        },
    )


def _unauthorized_session_response() -> JSONResponse:
    """Return a generic unauthorized response and clear the session cookie."""

    response = _access_token_response(
        {"detail": "Authentication session is invalid or expired."},
        status_code=401,
    )

    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=False,
        samesite="lax",
    )

    return response



@router.post("/logout")
async def logout(request: Request):
    broker = get_auth_broker_settings()
    settings = get_settings()

    origin_header = request.headers.get("origin")
    expected_origin = urlsplit(
        broker.auth_broker_frontend_url
    )
    actual_origin = urlsplit(origin_header or "")

    if (
        not origin_header
        or actual_origin.scheme != expected_origin.scheme
        or actual_origin.netloc.lower()
        != expected_origin.netloc.lower()
        or actual_origin.path
        or actual_origin.query
        or actual_origin.fragment
    ):
        return JSONResponse(
            {"detail": "Request origin is not allowed."},
            status_code=403,
        )

    session_id = request.cookies.get(
        SESSION_COOKIE_NAME
    )

    if session_id and 32 <= len(session_id) <= 256:
        session_id_hash = hash_token(session_id)
        pool = request.app.state.checkpoint_pool

        async with pool.connection() as connection:
            await revoke_auth_session(
                connection,
                session_id_hash,
            )

    post_logout_redirect_uri = (
        f"{broker.auth_broker_frontend_url.rstrip('/')}"
        "?auth=logged_out"
    )

    logout_parameters = urlencode(
        {
            "client_id": broker.keycloak_client_id,
            "post_logout_redirect_uri": (
                post_logout_redirect_uri
            ),
        }
    )

    keycloak_logout_url = (
        f"{settings.keycloak_issuer.rstrip('/')}"
        f"/protocol/openid-connect/logout"
        f"?{logout_parameters}"
    )

    response = RedirectResponse(
        url=keycloak_logout_url,
        status_code=303,
    )

    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=False,
        samesite="lax",
    )

    response.delete_cookie(
        key=BINDING_COOKIE_NAME,
        path="/auth",
        httponly=True,
        secure=False,
        samesite="lax",
    )

    return response



@router.post("/access-token")
async def get_access_token(request: Request):
    """Return a valid access token to the trusted Streamlit frontend."""

    broker = get_auth_broker_settings()
    settings = get_settings()

    # Reject requests that do not originate from the configured frontend.
    origin_header = request.headers.get("origin")

    expected_origin = urlsplit(
        broker.auth_broker_frontend_url
    )

    actual_origin = urlsplit(origin_header or "")

    if (
        not origin_header
        or actual_origin.scheme != expected_origin.scheme
        or actual_origin.netloc.lower() != expected_origin.netloc.lower()
        or actual_origin.path
        or actual_origin.query
        or actual_origin.fragment
    ):
        return _access_token_response(
            {"detail": "Request origin is not allowed."},
            status_code=403,
        )

    # The browser session identifier is opaque and stored only as a hash.
    session_id = request.cookies.get(SESSION_COOKIE_NAME)

    if (
        not isinstance(session_id, str)
        or not 32 <= len(session_id) <= 256
    ):
        return _unauthorized_session_response()

    session_id_hash = hash_token(session_id)
    pool = request.app.state.checkpoint_pool

    access_token = None
    access_expiry = None
    session_invalid = False

    try:
        async with pool.connection() as connection:
            # Keep the row lock until token retrieval or rotation completes.
            async with connection.transaction():
                session = await get_auth_session_for_update(
                    connection,
                    session_id_hash,
                )

                if session is None:
                    session_invalid = True

                elif (
                    session["issuer"] != settings.keycloak_issuer
                    or session["client_id"] != broker.keycloak_client_id
                ):
                    session_invalid = True

                else:
                    now = datetime.now(timezone.utc)

                    access_expiry = session[
                        "access_token_expires_at"
                    ]

                    if (
                        not isinstance(access_expiry, datetime)
                        or access_expiry.tzinfo is None
                    ):
                        session_invalid = True

                    elif access_expiry > (
                        now + timedelta(
                            seconds=ACCESS_TOKEN_REFRESH_LEEWAY_SECONDS
                        )
                    ):
                        # Existing access token is still sufficiently valid.
                        access_token = decrypt_token(
                            session["access_token_ciphertext"],
                            purpose="access_token",
                            record_id=session_id_hash,
                        )

                        if (
                            not isinstance(access_token, str)
                            or not access_token
                        ):
                            raise TokenEncryptionError(
                                "Stored access token is invalid."
                            )

                    else:
                        # Access token is expiring: rotate both tokens.
                        refresh_token = decrypt_token(
                            session["refresh_token_ciphertext"],
                            purpose="refresh_token",
                            record_id=session_id_hash,
                        )

                        token_data = await refresh_keycloak_tokens(
                            refresh_token
                        )

                        new_access_token = token_data["access_token"]
                        new_refresh_token = token_data["refresh_token"]
                        expires_in = token_data["expires_in"]
                        refresh_expires_in = token_data[
                            "refresh_expires_in"
                        ]

                        if (
                            not isinstance(new_access_token, str)
                            or not new_access_token
                            or not isinstance(new_refresh_token, str)
                            or not new_refresh_token
                            or not _valid_positive_number(expires_in)
                            or not _valid_positive_number(
                                refresh_expires_in
                            )
                        ):
                            raise OAuthProviderError(
                                "Keycloak returned invalid refreshed tokens."
                            )

                        refreshed_at = datetime.now(timezone.utc)

                        new_access_expiry = refreshed_at + timedelta(
                            seconds=expires_in
                        )

                        new_refresh_expiry = refreshed_at + timedelta(
                            seconds=refresh_expires_in
                        )

                        encrypted_access = encrypt_token(
                            new_access_token,
                            purpose="access_token",
                            record_id=session_id_hash,
                        )

                        encrypted_refresh = encrypt_token(
                            new_refresh_token,
                            purpose="refresh_token",
                            record_id=session_id_hash,
                        )

                        updated = await update_auth_session_tokens(
                            connection,
                            session_id_hash=session_id_hash,
                            access_token_ciphertext=encrypted_access,
                            refresh_token_ciphertext=encrypted_refresh,
                            access_token_expires_at=new_access_expiry,
                            refresh_token_expires_at=new_refresh_expiry,
                        )

                        if not updated:
                            raise OAuthProviderError(
                                "Authentication session could not be updated."
                            )

                        access_token = new_access_token
                        access_expiry = new_access_expiry

    except (
        OAuthProviderError,
        TokenEncryptionError,
        KeyError,
        TypeError,
        ValueError,
        OverflowError,
    ):
        logger.warning(
            "Authentication session token retrieval or refresh failed."
        )

        # Revoke the session after a failed token refresh or decryption.
        async with pool.connection() as connection:
            await revoke_auth_session(
                connection,
                session_id_hash,
            )

        session_invalid = True

    if session_invalid or not access_token or not access_expiry:
        return _unauthorized_session_response()

    remaining_seconds = max(
        0,
        int(
            (
                access_expiry - datetime.now(timezone.utc)
            ).total_seconds()
        ),
    )

    return _access_token_response(
        {
            "access_token": access_token,
            "token_type": "Bearer",
            "expires_in": remaining_seconds,
        }
    )
