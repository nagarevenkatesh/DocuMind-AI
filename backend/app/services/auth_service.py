"""Authentication service handling user accounts, credential verification, and sessions."""

import asyncio
from datetime import datetime, timezone
from typing import Dict, Optional
from uuid import uuid4

from app.core.exceptions import ConflictException, ValidationException
from app.core.logging import get_logger
from app.core.security import create_access_token, hash_password, verify_password
from app.schemas.auth import TokenResponse, UserLoginRequest, UserRegisterRequest, UserResponse

logger = get_logger("auth_service")


class UserRecord:
    """Internal representation of a user record."""

    def __init__(self, user_id: str, email: str, hashed_password: str, created_at: Optional[datetime] = None):
        self.user_id = user_id
        self.email = email.strip().lower()
        self.hashed_password = hashed_password
        self.created_at = created_at or datetime.now(timezone.utc)

    def to_response(self) -> UserResponse:
        return UserResponse(
            user_id=self.user_id,
            email=self.email,
            created_at=self.created_at,
        )


class AuthService:
    """Thread-safe user authentication and management service."""

    def __init__(self) -> None:
        self._users_by_id: Dict[str, UserRecord] = {}
        self._users_by_email: Dict[str, UserRecord] = {}
        self._lock = asyncio.Lock()
        self._seed_default_demo_user()

    def _seed_default_demo_user(self) -> None:
        """Seed a default demo account for testing and instant frontend evaluation."""
        demo_id = "user_demo_001"
        demo_email = "demo@documind.ai"
        demo_pw = "DocuMind2026!"
        hashed = hash_password(demo_pw)
        user = UserRecord(user_id=demo_id, email=demo_email, hashed_password=hashed)
        self._users_by_id[demo_id] = user
        self._users_by_email[demo_email] = user

    async def register_user(self, req: UserRegisterRequest) -> TokenResponse:
        """Register a new user account and return signed JWT token."""
        normalized_email = req.email.strip().lower()

        async with self._lock:
            if normalized_email in self._users_by_email:
                raise ConflictException(f"An account with email '{req.email}' already exists.")

            user_id = f"usr_{uuid4().hex[:12]}"
            hashed_pw = hash_password(req.password)
            user = UserRecord(user_id=user_id, email=normalized_email, hashed_password=hashed_pw)

            self._users_by_id[user_id] = user
            self._users_by_email[normalized_email] = user
            logger.info(f"Successfully registered new user: {normalized_email} ({user_id})")

        token = create_access_token({"sub": user.user_id, "user_id": user.user_id, "email": user.email})
        return TokenResponse(
            access_token=token,
            token_type="bearer",
            user=user.to_response(),
        )

    async def authenticate_user(self, req: UserLoginRequest) -> TokenResponse:
        """Authenticate user credentials and return signed JWT token."""
        normalized_email = req.email.strip().lower()

        user = self._users_by_email.get(normalized_email)
        if not user or not verify_password(req.password, user.hashed_password):
            logger.warning(f"Failed authentication attempt for email: {normalized_email}")
            raise ValidationException("Invalid email or password.")

        token = create_access_token({"sub": user.user_id, "user_id": user.user_id, "email": user.email})
        logger.info(f"User successfully authenticated: {normalized_email} ({user.user_id})")
        return TokenResponse(
            access_token=token,
            token_type="bearer",
            user=user.to_response(),
        )

    def get_user_by_id(self, user_id: str) -> Optional[UserResponse]:
        """Retrieve user profile by ID."""
        user = self._users_by_id.get(user_id)
        return user.to_response() if user else None

    def get_user_by_email(self, email: str) -> Optional[UserResponse]:
        """Retrieve user profile by email."""
        user = self._users_by_email.get(email.strip().lower())
        return user.to_response() if user else None

    def clear(self) -> None:
        """Clear user state (primarily for isolated test fixtures)."""
        self._users_by_id.clear()
        self._users_by_email.clear()
        self._seed_default_demo_user()


auth_service = AuthService()
