"""Credential encryption at rest using Fernet (AES-128-CBC + HMAC).

The encryption key is derived from SECRET_KEY (or a dedicated
ENCRYPTION_KEY env var) via SHA-256, so no separate key management
is required for development. In production, set ENCRYPTION_KEY to a
dedicated 32-byte url-safe base64 key.
"""

import base64
import hashlib
import logging
from typing import Optional

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings

logger = logging.getLogger(__name__)


def _get_fernet() -> Fernet:
    """Build a Fernet instance from the configured key."""
    key = getattr(settings, "ENCRYPTION_KEY", None)
    if key:
        # Assume it's already a valid Fernet key (32-byte url-safe base64).
        return Fernet(key.encode() if isinstance(key, str) else key)
    # Derive a stable key from SECRET_KEY.
    digest = hashlib.sha256(settings.SECRET_KEY.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_value(plaintext: Optional[str]) -> Optional[str]:
    """Encrypt a string, returning a base64 token. None passes through."""
    if plaintext is None or plaintext == "":
        return plaintext
    return _get_fernet().encrypt(plaintext.encode()).decode()


def decrypt_value(token: Optional[str]) -> Optional[str]:
    """Decrypt a Fernet token. Returns the original value on failure
    (graceful fallback for legacy plaintext rows)."""
    if token is None or token == "":
        return token
    try:
        return _get_fernet().decrypt(token.encode()).decode()
    except (InvalidToken, ValueError):
        # Legacy plaintext value that predates encryption.
        logger.warning(
            "decrypt_value: token failed Fernet decryption, "
            "returning as-is (legacy plaintext). Re-encrypt this value."
        )
        return token
