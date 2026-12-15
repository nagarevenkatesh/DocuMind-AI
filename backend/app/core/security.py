"""Security and cryptography utilities: password hashing, verification, and JWT operations."""

import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import jwt
from fastapi import Header, HTTPException, status
from sqlalchemy import select
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.core.database import session_scope
from app.core.models import User
from app.core.logging import get_logger

logger = get_logger("security")


class TokenData(BaseModel):
    """Payload data extracted from a verified JWT token."""

    user_id: str
    email: str
    exp: Optional[int] = None


def hash_password(password: str, salt: Optional[str] = None) -> str:
    """
    Hash a password securely using PBKDF2-HMAC-SHA256 with a unique salt.
    Format returned: salt$hash_hex
    """
    if salt is None:
        salt = secrets.token_hex(16)
    
    iterations = 100_000
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations,
    )
    return f"{salt}${derived.hex()}"


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify that a plaintext password matches the stored salted hash."""
    try:
        parts = hashed_password.split("$")
        if len(parts) != 2:
            return False
        salt, expected_hex = parts
        computed = hash_password(plain_password, salt=salt)
        return hmac.compare_digest(computed, hashed_password)
    except Exception as err:
        logger.warning("Password verification failed (%s).", type(err).__name__)
        return False


def create_access_token(
    data: Dict[str, Any],
    expires_delta: Optional[timedelta] = None,
) -> str:
    """Create a signed JWT access token."""
    settings = get_settings()
    to_encode = data.copy()

    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode.update({"exp": int(expire.timestamp()), "iat": int(now.timestamp())})
    encoded_jwt = jwt.encode(
        to_encode,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    return encoded_jwt


def decode_access_token(token: str) -> Dict[str, Any]:
    """
    Decode and validate a JWT access token.
    Raises HTTPException on invalid or expired tokens.
    """
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            options={"require": ["exp", "iat", "sub"]},
        )
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has expired. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def get_current_user(
    authorization: Optional[str] = Header(None, description="Bearer token header"),
) -> TokenData:
    """
    Central required-user dependency for private API routes.
    """
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    parts = authorization.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Authorization header format. Expected 'Bearer <token>'.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = parts[1]
    payload = decode_access_token(token)

    user_id = payload.get("sub") or payload.get("user_id")
    email = payload.get("email")

    if not user_id or not email or not payload.get("exp"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token payload is missing required user identity claims.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # JWT claims identify the principal, but PostgreSQL remains authoritative
    # for whether that account still exists and is allowed to use the service.
    async with session_scope() as session:
        user = await session.scalar(select(User).where(User.user_id == str(user_id)))
        if user is None or user.status != "active" or user.email != str(email).strip().lower():
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="The account associated with this token is unavailable.",
                headers={"WWW-Authenticate": "Bearer"},
            )

    return TokenData(user_id=str(user_id), email=str(email), exp=payload.get("exp"))
