"""Security and authentication test suite: Registration, login, JWT validation, and password security."""

import pytest
from fastapi.testclient import TestClient

from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.main import app
from app.services.auth_service import auth_service


@pytest.fixture(autouse=True)
def reset_auth_service():
    """Reset auth store between tests."""
    auth_service.clear()
    yield
    auth_service.clear()


def test_password_hashing_and_verification():
    """Test PBKDF2 password hashing produces salted hashes and verifies accurately."""
    password = "TestStrongPassword2026!"
    hashed = hash_password(password)

    # Must contain salt delimiter
    assert "$" in hashed
    assert hashed != password

    # Verification must succeed
    assert verify_password(password, hashed) is True

    # Verification with wrong password must fail
    assert verify_password("WrongPassword123", hashed) is False

    # Two hashes of identical password must have distinct salts
    hashed_second = hash_password(password)
    assert hashed != hashed_second
    assert verify_password(password, hashed_second) is True


def test_jwt_creation_and_decoding():
    """Test JWT token encoding, payload integrity, and decoding."""
    payload = {"sub": "usr_test123", "email": "test@documind.ai"}
    token = create_access_token(payload)

    assert isinstance(token, str)
    decoded = decode_access_token(token)

    assert decoded["sub"] == "usr_test123"
    assert decoded["email"] == "test@documind.ai"
    assert "exp" in decoded


def test_user_registration_success(client: TestClient):
    """Test user registration endpoint with valid credentials."""
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "alice@example.com", "password": "SecurePassword123!"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    assert "access_token" in body["data"]
    assert body["data"]["user"]["email"] == "alice@example.com"
    assert body["data"]["token_type"] == "bearer"


def test_user_registration_duplicate_email_rejected(client: TestClient):
    """Test duplicate registration returns 409 Conflict."""
    payload = {"email": "duplicate@example.com", "password": "SecurePassword123!"}
    res1 = client.post("/api/v1/auth/register", json=payload)
    assert res1.status_code == 201

    res2 = client.post("/api/v1/auth/register", json=payload)
    assert res2.status_code == 409
    assert res2.json()["success"] is False


def test_user_registration_short_password_rejected(client: TestClient):
    """Test passwords under 8 characters are rejected with validation error."""
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "short@example.com", "password": "short"},
    )
    assert response.status_code == 422


def test_user_login_success(client: TestClient):
    """Test user login with valid credentials."""
    # First register
    client.post(
        "/api/v1/auth/register",
        json={"email": "bob@example.com", "password": "BobSecurePassword123!"},
    )

    # Login
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "bob@example.com", "password": "BobSecurePassword123!"},
    )

    assert login_res.status_code == 200
    body = login_res.json()
    assert body["success"] is True
    assert "access_token" in body["data"]
    assert body["data"]["user"]["email"] == "bob@example.com"


def test_user_login_invalid_password_rejected(client: TestClient):
    """Test login with wrong password returns 400 error."""
    client.post(
        "/api/v1/auth/register",
        json={"email": "charlie@example.com", "password": "CharliePassword123!"},
    )

    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "charlie@example.com", "password": "WrongPassword999!"},
    )

    assert login_res.status_code == 422
    assert login_res.json()["success"] is False


def test_auth_me_endpoint_with_valid_and_invalid_tokens(client: TestClient):
    """Test GET /api/v1/auth/me requires valid Bearer token."""
    # 1. Unauthenticated request -> 401
    unauth_res = client.get("/api/v1/auth/me")
    assert unauth_res.status_code == 401

    # 2. Invalid/tampered token -> 401
    tampered_res = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer invalid.tampered.token"},
    )
    assert tampered_res.status_code == 401

    # 3. Valid authenticated request
    reg_res = client.post(
        "/api/v1/auth/register",
        json={"email": "dana@example.com", "password": "DanaSecurePassword123!"},
    )
    token = reg_res.json()["data"]["access_token"]

    auth_res = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert auth_res.status_code == 200
    assert auth_res.json()["data"]["email"] == "dana@example.com"
