"""
app/middleware/auth.py — JWT validation and RBAC dependencies

FastAPI uses "dependencies" — functions injected into route handlers.
These are our auth dependencies:

  get_current_user    → any authenticated user (candidate or admin)
  require_candidate   → only candidates
  require_admin       → only admins or super_admins
  require_super_admin → only super_admin

Usage in a route:
    @router.get("/jobs")
    async def list_jobs(user: User = Depends(require_candidate)):
        ...

If the user is wrong role → FastAPI returns 403 automatically.
If the token is invalid/missing → FastAPI returns 401 automatically.
"""

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.models.models import User, UserRole


# HTTPBearer reads the "Authorization: Bearer <token>" header automatically
bearer_scheme = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    Validates the JWT and returns the current user from the database.

    Steps:
      1. Extract the JWT from the Authorization header
      2. Decode and verify it using our JWT_SECRET
      3. Extract the user_id from the token payload
      4. Fetch the user from Postgres
      5. Return the User object (or raise 401)
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM],
        )
        user_id: str | None = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    # Fetch user from DB to ensure they still exist and are active
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if user is None or not user.is_active:
        raise credentials_exception

    return user


async def require_candidate(
    current_user: User = Depends(get_current_user),
) -> User:
    """Only allows candidates through. Blocks admins."""
    if current_user.role != UserRole.candidate:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Candidate access required",
        )
    return current_user


async def require_admin(
    current_user: User = Depends(get_current_user),
) -> User:
    """Allows admin and super_admin. Blocks candidates."""
    if current_user.role not in (UserRole.admin, UserRole.super_admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )
    return current_user


async def require_super_admin(
    current_user: User = Depends(get_current_user),
) -> User:
    """Only allows super_admin. Used for destructive or system-level actions."""
    if current_user.role != UserRole.super_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Super admin access required",
        )
    return current_user
