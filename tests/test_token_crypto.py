
import pytest

from app.api.security.token_crypto import (
    TokenEncryptionError,
    decrypt_token,
    encrypt_token,
)


def test_encrypt_decrypt_round_trip():
    plaintext = "dummy-refresh-token"

    encrypted = encrypt_token(
        plaintext,
        "refresh_token",
        "session-001",
    )

    assert encrypted != plaintext.encode("utf-8")
    assert decrypt_token(
        encrypted,
        "refresh_token",
        "session-001",
    ) == plaintext


def test_encryption_uses_unique_nonces():
    first = encrypt_token(
        "same-token",
        "refresh_token",
        "session-001",
    )
    second = encrypt_token(
        "same-token",
        "refresh_token",
        "session-001",
    )

    assert first[:12] != second[:12]
    assert first != second


@pytest.mark.parametrize(
    ("purpose", "record_id"),
    [
        ("access_token", "session-001"),
        ("refresh_token", "session-002"),
        ("pkce_verifier", "transaction-001"),
    ],
)
def test_valid_encryption_context(purpose, record_id):
    encrypted = encrypt_token(
        "dummy-secret",
        purpose,
        record_id,
    )

    assert decrypt_token(
        encrypted,
        purpose,
        record_id,
    ) == "dummy-secret"


def test_wrong_purpose_is_rejected():
    encrypted = encrypt_token(
        "dummy-token",
        "refresh_token",
        "session-001",
    )

    with pytest.raises(TokenEncryptionError):
        decrypt_token(
            encrypted,
            "access_token",
            "session-001",
        )


def test_wrong_record_id_is_rejected():
    encrypted = encrypt_token(
        "dummy-token",
        "refresh_token",
        "session-001",
    )

    with pytest.raises(TokenEncryptionError):
        decrypt_token(
            encrypted,
            "refresh_token",
            "session-002",
        )


def test_tampered_ciphertext_is_rejected():
    encrypted = encrypt_token(
        "dummy-token",
        "refresh_token",
        "session-001",
    )

    tampered = encrypted[:-1] + bytes([encrypted[-1] ^ 1])

    with pytest.raises(TokenEncryptionError):
        decrypt_token(
            tampered,
            "refresh_token",
            "session-001",
        )


@pytest.mark.parametrize(
    "payload",
    [
        b"",
        b"short",
        b"x" * 20,
    ],
)
def test_malformed_payload_is_rejected(payload):
    with pytest.raises(TokenEncryptionError):
        decrypt_token(
            payload,
            "refresh_token",
            "session-001",
        )


def test_empty_plaintext_is_rejected():
    with pytest.raises(ValueError):
        encrypt_token(
            "",
            "refresh_token",
            "session-001",
        )
