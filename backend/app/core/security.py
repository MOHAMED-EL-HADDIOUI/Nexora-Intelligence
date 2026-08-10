from datetime import datetime, timedelta
from typing import Optional, Union

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain password against a hashed password."""
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """Hash a password."""
    return pwd_context.hash(password)


def create_access_token(
    subject: Union[str, int],
    expires_delta: Optional[timedelta] = None,
    additional_claims: Optional[dict] = None,
) -> str:
    """Create a JWT access token."""
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(
            minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
        )

    to_encode = {"exp": expire, "sub": str(subject), "type": "access"}

    if additional_claims:
        to_encode.update(additional_claims)

    encoded_jwt = jwt.encode(
        to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM
    )
    return encoded_jwt


def create_refresh_token(
    subject: Union[str, int], expires_delta: Optional[timedelta] = None
) -> str:
    """Create a JWT refresh token."""
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

    to_encode = {"exp": expire, "sub": str(subject), "type": "refresh"}

    encoded_jwt = jwt.encode(
        to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM
    )
    return encoded_jwt


def decode_token(token: str) -> Optional[dict]:
    """Decode and validate a JWT token."""
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
        return payload
    except JWTError:
        return None


def verify_token(token: str, token_type: str = "access") -> Optional[dict]:
    """Verify a token and check its type."""
    payload = decode_token(token)
    if not payload:
        return None

    if payload.get("type") != token_type:
        return None

    return payload


# --- SQL Query Sanitization ---

# Keywords that indicate write operations
_WRITE_KEYWORDS = {
    "INSERT",
    "UPDATE",
    "DELETE",
    "DROP",
    "ALTER",
    "CREATE",
    "TRUNCATE",
    "GRANT",
    "REVOKE",
    "EXEC",
    "EXECUTE",
    "MERGE",
    "UPSERT",
    "REPLACE",
    "CALL",
    "DO",
}

# Patterns that indicate SQL injection attempts
_INJECTION_PATTERNS = [
    r";\s*\w",  # Multiple statements
    r"--",  # SQL comment
    r"/\*",  # Block comment start
    r"\*/",  # Block comment end
    r"\bUNION\b.*\bSELECT\b",  # UNION injection
    r"\bOR\b\s+\d+\s*=\s*\d+",  # OR 1=1
    r"\bOR\b\s+'.*'\s*=\s*'",  # OR 'a'='a'
]


def sanitize_query(query: str) -> str:
    """
    Validate that a SQL query is read-only (SELECT only).

    Raises ValueError if the query contains write operations or injection patterns.
    Returns the cleaned query if valid.
    """
    import re

    if not query or not query.strip():
        raise ValueError("Query cannot be empty")

    cleaned = query.strip()

    # Check for write keywords at the start
    first_word = cleaned.split()[0].upper()
    if first_word in _WRITE_KEYWORDS:
        raise ValueError(f"Only SELECT queries are allowed. Got: {first_word}")

    # Must start with SELECT or WITH
    if first_word not in ("SELECT", "WITH", "EXPLAIN", "SHOW", "DESCRIBE"):
        raise ValueError(f"Only SELECT queries are allowed. Got: {first_word}")

    # Check for injection patterns (raise with "Only SELECT" for consistency)
    for pattern in _INJECTION_PATTERNS:
        if re.search(pattern, cleaned, re.IGNORECASE):
            raise ValueError(
                f"Only SELECT queries are allowed. Query contains forbidden pattern"
            )

    # Check for write keywords as standalone words (not substrings like "created_at")
    for keyword in _WRITE_KEYWORDS:
        if re.search(rf"\b{keyword}\b", cleaned, re.IGNORECASE):
            raise ValueError(
                f"Only SELECT queries are allowed. Found write operation: {keyword}"
            )

    return cleaned


# --- Field-Level Encryption ---

_encryption_key = None


def _get_encryption_key():
    """Get or derive the encryption key from settings."""
    global _encryption_key
    if _encryption_key is None:
        import base64
        import hashlib

        from cryptography.fernet import Fernet

        # Derive a Fernet-compatible key from the SECRET_KEY
        key_bytes = hashlib.sha256(settings.SECRET_KEY.encode()).digest()
        _encryption_key = base64.urlsafe_b64encode(key_bytes)
    return _encryption_key


def encrypt_value(value: str) -> bytes:
    """Encrypt a string value using Fernet symmetric encryption."""
    from cryptography.fernet import Fernet

    key = _get_encryption_key()
    f = Fernet(key)
    return f.encrypt(value.encode())


def decrypt_value(encrypted_value) -> str:
    """Decrypt a Fernet-encrypted value back to string."""
    from cryptography.fernet import Fernet

    key = _get_encryption_key()
    f = Fernet(key)

    if isinstance(encrypted_value, str):
        encrypted_value = encrypted_value.encode()

    return f.decrypt(encrypted_value).decode()
