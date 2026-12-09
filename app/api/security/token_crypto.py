
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import get_auth_broker_settings


_NONCE_LENGTH = 12
_MIN_CIPHERTEXT_LENGTH = 16
_AAD_PREFIX = b"coldchain-auth:v1"


class TokenEncryptionError(Exception):
    """Raised when encrypted authentication data cannot be processed."""


def _build_aad(purpose: str, record_id: str) -> bytes:
    if not purpose or not record_id:
        raise ValueError("Encryption purpose and record ID are required.")

    return b":".join(
        (
            _AAD_PREFIX,
            purpose.encode("utf-8"),
            record_id.encode("utf-8"),
        )
    )


def encrypt_token(plaintext: str, purpose: str, record_id: str) -> bytes:
    """Encrypt a value using AES-256-GCM."""

    if not isinstance(plaintext, str) or not plaintext:
        raise ValueError("Plaintext must be a non-empty string.")

    key = get_auth_broker_settings().encryption_key_bytes
    nonce = os.urandom(_NONCE_LENGTH)
    aad = _build_aad(purpose, record_id)

    encrypted = AESGCM(key).encrypt(
        nonce,
        plaintext.encode("utf-8"),
        aad,
    )

    return nonce + encrypted


def decrypt_token(
    encrypted_payload: bytes,
    purpose: str,
    record_id: str,
) -> str:
    """Decrypt and authenticate an AES-256-GCM encrypted value."""

    if not isinstance(encrypted_payload, bytes):
        raise TokenEncryptionError("Encrypted payload has an invalid format.")

    if len(encrypted_payload) < _NONCE_LENGTH + _MIN_CIPHERTEXT_LENGTH:
        raise TokenEncryptionError("Encrypted payload is incomplete.")

    key = get_auth_broker_settings().encryption_key_bytes
    nonce = encrypted_payload[:_NONCE_LENGTH]
    ciphertext = encrypted_payload[_NONCE_LENGTH:]
    aad = _build_aad(purpose, record_id)

    try:
        plaintext = AESGCM(key).decrypt(nonce, ciphertext, aad)
        return plaintext.decode("utf-8")
    except (InvalidTag, UnicodeDecodeError, ValueError) as exc:
        raise TokenEncryptionError(
            "Encrypted authentication data failed verification."
        ) from exc
