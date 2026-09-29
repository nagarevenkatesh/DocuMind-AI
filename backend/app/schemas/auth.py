"""Pydantic schemas for authentication, registration, login, and user profile management."""

import re
from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, Field, field_validator


EMAIL_REGEX = re.compile(r"^[\w\.-]+@[\w\.-]+\.\w+$")


class UserRegisterRequest(BaseModel):
    """Payload for registering a new user."""

    email: str = Field(..., description="Valid user email address", example="user@documind.ai")
    password: str = Field(..., min_length=8, description="User password (minimum 8 characters)", example="SecurePassword123!")

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        clean = v.strip().lower()
        if not EMAIL_REGEX.match(clean):
            raise ValueError(f"Invalid email address format: '{v}'")
        return clean


class UserLoginRequest(BaseModel):
    """Payload for authenticating an existing user."""

    email: str = Field(..., description="User email address", example="user@documind.ai")
    password: str = Field(..., description="User password", example="SecurePassword123!")

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        clean = v.strip().lower()
        if not EMAIL_REGEX.match(clean):
            raise ValueError(f"Invalid email address format: '{v}'")
        return clean


class UserResponse(BaseModel):
    """Public user profile schema."""

    user_id: str = Field(..., description="Unique user identifier", example="usr_abc123")
    email: str = Field(..., description="User email address", example="user@documind.ai")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="User creation timestamp")


class TokenResponse(BaseModel):
    """Authentication token response schema."""

    access_token: str = Field(..., description="Signed JWT access token")
    token_type: str = Field("bearer", description="Token type identifier")
    user: UserResponse = Field(..., description="Authenticated user profile")
