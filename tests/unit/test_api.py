"""Unit tests for API schemas, password hashing, and JWT utilities."""

import pytest
from pydantic import ValidationError

from src.api.dependencies import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from src.api.schemas.user import LoginRequest, UserCreate, UserResponse
from src.api.schemas.transaction import TransactionCreate, TransactionResponse


class TestPasswordUtils:
    def test_hash_and_verify(self):
        password = "SecureP@ss123"
        hashed = hash_password(password)
        assert hashed != password
        assert verify_password(password, hashed)
        assert not verify_password("wrong", hashed)

    def test_different_hashes(self):
        h1 = hash_password("test")
        h2 = hash_password("test")
        # bcrypt produces different hashes each time
        assert h1 != h2
        assert verify_password("test", h1)
        assert verify_password("test", h2)


class TestJWT:
    def test_create_and_decode_access_token(self):
        token = create_access_token("user-123", "admin")
        payload = decode_token(token)
        assert payload["sub"] == "user-123"
        assert payload["role"] == "admin"
        assert payload["type"] == "access"

    def test_create_and_decode_refresh_token(self):
        token = create_refresh_token("user-456")
        payload = decode_token(token)
        assert payload["sub"] == "user-456"
        assert payload["type"] == "refresh"

    def test_invalid_token_raises(self):
        from fastapi import HTTPException
        with pytest.raises(HTTPException):
            decode_token("invalid.token.here")


class TestSchemas:
    def test_login_request_valid(self):
        req = LoginRequest(email="test@example.com", password="password123")
        assert req.email == "test@example.com"

    def test_login_request_invalid_email(self):
        with pytest.raises(ValidationError):
            LoginRequest(email="not-an-email", password="password")

    def test_user_create_short_password(self):
        with pytest.raises(ValidationError):
            UserCreate(email="test@example.com", full_name="Test", password="short")

    def test_user_create_valid(self):
        user = UserCreate(
            email="test@example.com",
            full_name="Test User",
            password="ValidP@ss123",
            role="viewer",
        )
        assert user.role == "viewer"

    def test_transaction_create_valid(self):
        from datetime import datetime, timezone
        txn = TransactionCreate(
            timestamp=datetime.now(timezone.utc),
            amount=100.50,
            category="Food & Dining",
        )
        assert txn.currency == "USD"
        assert txn.source == "manual"
