"""Tests for security utilities: sanitize_query and encryption."""
import pytest
from app.core.security import sanitize_query, encrypt_value, decrypt_value


class TestSanitizeQuery:
    """Test SQL injection prevention in sanitize_query."""

    def test_allows_select(self):
        assert sanitize_query("SELECT * FROM users") == "SELECT * FROM users"

    def test_allows_select_with_where(self):
        assert sanitize_query("SELECT id FROM users WHERE active = true") == \
            "SELECT id FROM users WHERE active = true"

    def test_allows_with_cte(self):
        query = "WITH active_users AS (SELECT * FROM users WHERE active = true) SELECT * FROM active_users"
        assert sanitize_query(query) == query

    def test_blocks_insert(self):
        with pytest.raises(ValueError, match="Only SELECT"):
            sanitize_query("INSERT INTO users VALUES (1, 'hacker')")

    def test_blocks_update(self):
        with pytest.raises(ValueError, match="Only SELECT"):
            sanitize_query("UPDATE users SET active = false")

    def test_blocks_delete(self):
        with pytest.raises(ValueError, match="Only SELECT"):
            sanitize_query("DELETE FROM users")

    def test_blocks_drop(self):
        with pytest.raises(ValueError, match="Only SELECT"):
            sanitize_query("DROP TABLE users")

    def test_blocks_alter(self):
        with pytest.raises(ValueError, match="Only SELECT"):
            sanitize_query("ALTER TABLE users ADD COLUMN hacked BOOLEAN")

    def test_blocks_create(self):
        with pytest.raises(ValueError, match="Only SELECT"):
            sanitize_query("CREATE TABLE hacked (id INT)")

    def test_blocks_truncate(self):
        with pytest.raises(ValueError, match="Only SELECT"):
            sanitize_query("TRUNCATE TABLE users")

    def test_blocks_grant(self):
        with pytest.raises(ValueError, match="Only SELECT"):
            sanitize_query("GRANT ALL ON users TO hacker")

    def test_blocks_revoke(self):
        with pytest.raises(ValueError, match="Only SELECT"):
            sanitize_query("REVOKE ALL ON users FROM admin")

    def test_blocks_exec(self):
        with pytest.raises(ValueError, match="Only SELECT"):
            sanitize_query("EXEC sp_configure 'show advanced options', 1")

    def test_blocks_execute(self):
        with pytest.raises(ValueError, match="Only SELECT"):
            sanitize_query("EXECUTE sp_msforeachtable 'DROP TABLE ?'")

    def test_blocks_multiple_statements(self):
        with pytest.raises(ValueError, match="Only SELECT"):
            sanitize_query("SELECT * FROM users; DROP TABLE users;")

    def test_blocks_comment_injection(self):
        with pytest.raises(ValueError, match="Only SELECT"):
            sanitize_query("SELECT * FROM users -- comment")

    def test_blocks_union_select(self):
        with pytest.raises(ValueError, match="Only SELECT"):
            sanitize_query("SELECT * FROM users UNION SELECT * FROM passwords")

    def test_allows_complex_select(self):
        query = """SELECT u.id, u.name, COUNT(o.id) as order_count
            FROM users u
            LEFT JOIN orders o ON u.id = o.user_id
            WHERE u.created_at > '2024-01-01'
            GROUP BY u.id, u.name
            HAVING COUNT(o.id) > 5
            ORDER BY order_count DESC
            LIMIT 100"""
        assert sanitize_query(query) == query

    def test_strips_whitespace(self):
        assert sanitize_query("  SELECT 1  ") == "SELECT 1"

    def test_empty_query_raises(self):
        with pytest.raises(ValueError):
            sanitize_query("")

    def test_none_raises(self):
        with pytest.raises(ValueError):
            sanitize_query(None)


class TestEncryption:
    """Test encryption/decryption round-trip."""

    def test_encrypt_decrypt_roundtrip(self):
        original = "my-secret-password-123"
        encrypted = encrypt_value(original)
        decrypted = decrypt_value(encrypted)
        assert decrypted == original

    def test_encrypted_is_different(self):
        original = "my-secret-password-123"
        encrypted = encrypt_value(original)
        assert encrypted != original

    def test_encrypt_produces_bytes(self):
        encrypted = encrypt_value("test")
        assert isinstance(encrypted, bytes)

    def test_decrypt_accepts_bytes(self):
        encrypted = encrypt_value("test")
        decrypted = decrypt_value(encrypted)
        assert decrypted == "test"

    def test_decrypt_accepts_string(self):
        encrypted = encrypt_value("test")
        decrypted = decrypt_value(encrypted.decode())
        assert decrypted == "test"

    def test_different_values_different_ciphertext(self):
        enc1 = encrypt_value("password1")
        enc2 = encrypt_value("password2")
        assert enc1 != enc2

    def test_same_value_different_ciphertext(self):
        # Fernet uses random IV, so same plaintext produces different ciphertext
        enc1 = encrypt_value("same")
        enc2 = encrypt_value("same")
        assert enc1 != enc2
        assert decrypt_value(enc1) == decrypt_value(enc2) == "same"

    def test_empty_string(self):
        encrypted = encrypt_value("")
        decrypted = decrypt_value(encrypted)
        assert decrypted == ""

    def test_unicode(self):
        original = "пароль密码🔐"
        encrypted = encrypt_value(original)
        decrypted = decrypt_value(encrypted)
        assert decrypted == original

    def test_long_value(self):
        original = "x" * 10000
        encrypted = encrypt_value(original)
        decrypted = decrypt_value(encrypted)
        assert decrypted == original
