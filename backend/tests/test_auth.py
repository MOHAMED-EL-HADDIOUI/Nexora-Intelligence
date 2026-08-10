"""Tests for authentication flow."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timedelta
import uuid


class TestPasswordHashing:
    """Test password hashing utilities."""

    def test_hash_password(self):
        from app.core.security import get_password_hash
        hashed = get_password_hash("mypassword123")
        assert hashed != "mypassword123"
        assert len(hashed) > 20

    def test_verify_password_correct(self):
        from app.core.security import get_password_hash, verify_password
        password = "mypassword123"
        hashed = get_password_hash(password)
        assert verify_password(password, hashed) is True

    def test_verify_password_incorrect(self):
        from app.core.security import get_password_hash, verify_password
        hashed = get_password_hash("mypassword123")
        assert verify_password("wrongpassword", hashed) is False

    def test_different_passwords_different_hashes(self):
        from app.core.security import get_password_hash
        hash1 = get_password_hash("password1")
        hash2 = get_password_hash("password2")
        assert hash1 != hash2

    def test_same_password_different_hashes(self):
        from app.core.security import get_password_hash
        hash1 = get_password_hash("samepassword")
        hash2 = get_password_hash("samepassword")
        # bcrypt uses random salt
        assert hash1 != hash2


class TestJWTTokens:
    """Test JWT token creation and validation."""

    def test_create_access_token(self):
        from app.core.security import create_access_token
        token = create_access_token(subject="user123")
        assert isinstance(token, str)
        assert len(token) > 50

    def test_decode_token(self):
        from app.core.security import create_access_token, decode_token
        user_id = str(uuid.uuid4())
        token = create_access_token(subject=user_id)
        payload = decode_token(token)
        assert payload["sub"] == user_id

    def test_token_with_additional_claims(self):
        from app.core.security import create_access_token, decode_token
        token = create_access_token(
            subject="user123",
            additional_claims={"type": "password_reset", "workspace": "ws456"}
        )
        payload = decode_token(token)
        assert payload["sub"] == "user123"
        assert payload["type"] == "password_reset"
        assert payload["workspace"] == "ws456"

    def test_expired_token(self):
        from app.core.security import create_access_token, decode_token
        # Create token that expired 1 hour ago
        token = create_access_token(
            subject="user123",
            expires_delta=timedelta(hours=-1)
        )
        result = decode_token(token)
        assert result is None  # decode_token returns None on failure

    def test_invalid_token(self):
        from app.core.security import decode_token
        result = decode_token("invalid.token.here")
        assert result is None

    def test_token_type_claim(self):
        from app.core.security import create_access_token, decode_token
        token = create_access_token(
            subject="user123",
            additional_claims={"type": "password_reset"}
        )
        payload = decode_token(token)
        assert payload.get("type") == "password_reset"


class TestAuthEndpoints:
    """Test auth API endpoints (mocked)."""

    def _get_auth_routes(self):
        """Load auth module directly from file to avoid duckdb dependency chain."""
        import importlib.util
        import pathlib
        auth_path = pathlib.Path(__file__).parent.parent / "app" / "api" / "v1" / "auth.py"
        spec = importlib.util.spec_from_file_location("auth_module", auth_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return [r.path for r in mod.router.routes]

    def test_register_endpoint_exists(self):
        routes = self._get_auth_routes()
        assert any("register" in r for r in routes)

    def test_login_endpoint_exists(self):
        routes = self._get_auth_routes()
        assert any("login" in r for r in routes)

    def test_refresh_endpoint_exists(self):
        routes = self._get_auth_routes()
        assert any("refresh" in r for r in routes)

    def test_forgot_password_endpoint_exists(self):
        routes = self._get_auth_routes()
        assert any("forgot-password" in r for r in routes)

    def test_reset_password_endpoint_exists(self):
        routes = self._get_auth_routes()
        assert any("reset-password" in r for r in routes)

    def test_change_password_endpoint_exists(self):
        routes = self._get_auth_routes()
        assert any("change-password" in r for r in routes)


class TestWorkspaceEndpoints:
    """Test workspace API endpoints exist."""

    def test_workspace_routes(self):
        import importlib.util
        import pathlib
        auth_path = pathlib.Path(__file__).parent.parent / "app" / "api" / "v1" / "auth.py"
        spec = importlib.util.spec_from_file_location("auth_module_ws", auth_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        routes = [r.path for r in mod.workspace_router.routes]
        assert any("workspace" in r or r == "/" or r == "" for r in routes)
        assert any("invite" in r for r in routes)
