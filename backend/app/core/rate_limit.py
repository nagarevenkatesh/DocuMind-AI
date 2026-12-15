"""Bounded per-user request limits for authenticated expensive operations."""
from typing import Callable

from fastapi import Depends, HTTPException, status

from app.core.config import get_settings
from app.core.security import TokenData, get_current_user
from app.core.rate_limit_store import InProcessRateLimiter


rate_limiter = InProcessRateLimiter()


def user_rate_limit(scope: str, limit: int, window_seconds: int = 60) -> Callable:
    """Build a FastAPI dependency keyed to the authenticated account ID."""
    async def enforce(current_user: TokenData = Depends(get_current_user)) -> None:
        if not get_settings().RATE_LIMIT_ENABLED:
            return
        retry_after = rate_limiter.check(scope, current_user.user_id, limit, window_seconds)
        if retry_after is not None:
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Request limit reached. Retry after the indicated interval.",
                headers={"Retry-After": str(retry_after)})
    return enforce
