"""PostgreSQL-backed user authentication service."""

from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.config import Settings, get_settings
from app.core.database import session_scope
from app.core.exceptions import ConflictException, ValidationException
from app.core.logging import get_logger
from app.core.models import User
from app.core.security import create_access_token, hash_password, verify_password
from app.schemas.auth import TokenResponse, UserLoginRequest, UserRegisterRequest, UserResponse

logger = get_logger("auth_service")


def _user_response(user: User) -> UserResponse:
    return UserResponse(user_id=user.user_id, email=user.email, created_at=user.created_at)


class AuthService:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    async def register_user(self, req: UserRegisterRequest) -> TokenResponse:
        normalized_email = req.email.strip().lower()
        try:
            async with session_scope() as session:
                existing = await session.scalar(select(User).where(User.email == normalized_email))
                if existing:
                    raise ConflictException("An account with this email already exists.")
                user = User(user_id=f"usr_{uuid4().hex[:12]}", email=normalized_email, hashed_password=hash_password(req.password))
                session.add(user)
                await session.flush()
                response = _user_response(user)
                user_id = user.user_id
        except IntegrityError as exc:
            raise ConflictException("An account with this email already exists.") from exc
        token = create_access_token({"sub": user_id, "user_id": user_id, "email": response.email})
        logger.info("Registered account.")
        return TokenResponse(access_token=token, token_type="bearer", user=response)

    async def authenticate_user(self, req: UserLoginRequest) -> TokenResponse:
        async with session_scope() as session:
            user = await session.scalar(select(User).where(User.email == req.email.strip().lower()))
            if not user or user.status != "active" or not verify_password(req.password, user.hashed_password):
                logger.warning("Failed authentication attempt.")
                raise ValidationException("Invalid email or password.")
            response = _user_response(user)
            claims = {"sub": user.user_id, "user_id": user.user_id, "email": user.email}
        return TokenResponse(access_token=create_access_token(claims), token_type="bearer", user=response)

    async def get_user_by_id(self, user_id: str) -> UserResponse | None:
        async with session_scope() as session:
            user = await session.scalar(select(User).where(User.user_id == user_id))
            return _user_response(user) if user else None

    async def get_user_by_email(self, email: str) -> UserResponse | None:
        async with session_scope() as session:
            user = await session.scalar(select(User).where(User.email == email.strip().lower()))
            return _user_response(user) if user else None

    async def ensure_demo_user(self) -> None:
        if not (self.settings.DEMO_ACCOUNT_ENABLED and self.settings.ENVIRONMENT == "development"):
            return
        async with session_scope() as session:
            existing = await session.scalar(select(User).where(User.email == "demo@documind.ai"))
            if existing is None:
                session.add(User(user_id="user_demo_001", email="demo@documind.ai", hashed_password=hash_password("DocuMind2026!")))


auth_service = AuthService()
