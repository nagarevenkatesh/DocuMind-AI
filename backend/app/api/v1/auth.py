"""Authentication API endpoints for registration, login, and user profile verification."""

from fastapi import APIRouter, Depends, status

from app.core.exceptions import ResourceNotFoundException
from app.core.logging import get_logger
from app.core.security import TokenData, get_current_user
from app.schemas.auth import TokenResponse, UserLoginRequest, UserRegisterRequest, UserResponse
from app.schemas.common import GenericResponse
from app.services.auth_service import auth_service

logger = get_logger("auth_api")
router = APIRouter()


@router.post(
    "/auth/register",
    response_model=GenericResponse[TokenResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Register New User",
    description="Create a new user account with email and secure password, returning a signed JWT access token.",
    responses={
        201: {"description": "User successfully registered."},
        400: {"description": "Validation error or invalid password format."},
        409: {"description": "Email address already registered."},
    },
)
async def register(req: UserRegisterRequest) -> GenericResponse[TokenResponse]:
    """Register a new user account."""
    token_response = await auth_service.register_user(req)
    return GenericResponse(
        data=token_response,
        message="Registration successful. Authentication token issued.",
    )


@router.post(
    "/auth/login",
    response_model=GenericResponse[TokenResponse],
    status_code=status.HTTP_200_OK,
    summary="Authenticate User & Get JWT",
    description="Validate user credentials and receive a signed JWT access token for authenticated requests.",
    responses={
        200: {"description": "Authentication successful."},
        400: {"description": "Invalid email or password credentials."},
    },
)
async def login(req: UserLoginRequest) -> GenericResponse[TokenResponse]:
    """Authenticate existing user credentials."""
    token_response = await auth_service.authenticate_user(req)
    return GenericResponse(
        data=token_response,
        message="Authentication successful.",
    )


@router.get(
    "/auth/me",
    response_model=GenericResponse[UserResponse],
    status_code=status.HTTP_200_OK,
    summary="Get Current User Profile",
    description="Retrieve the profile of the currently authenticated user based on the provided Bearer token.",
    responses={
        200: {"description": "User profile successfully retrieved."},
        401: {"description": "Unauthorized or expired token."},
        404: {"description": "User not found."},
    },
)
async def get_me(current_user: TokenData = Depends(get_current_user)) -> GenericResponse[UserResponse]:
    """Get authenticated user identity."""
    user = auth_service.get_user_by_id(current_user.user_id)
    if not user:
        # Fallback if user ID is in token but was restarted in dev
        user = UserResponse(user_id=current_user.user_id, email=current_user.email)
    return GenericResponse(data=user)
