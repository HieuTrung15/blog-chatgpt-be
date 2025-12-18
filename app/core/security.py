from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import Depends, HTTPException, Request, Response, status
from jose import JWTError, jwt
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.csrf import CSRF_COOKIE_NAME, generate_csrf_token, validate_csrf
from app.core.database import get_async_session
from app.models.enums import UserRole
from app.models.user import User
from app.repositories.users import get_user_by_id


ACCESS_TOKEN_COOKIE_NAME = "access_token"


def create_access_token(*, user_id: uuid.UUID, role: UserRole) -> tuple[str, int]:
    expires_delta = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    expire = datetime.now(timezone.utc) + expires_delta
    payload = {"sub": str(user_id), "role": role.value, "exp": expire}
    token = jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token, int(expires_delta.total_seconds())


def _get_bearer_token(request: Request) -> str | None:
    auth = request.headers.get("authorization")
    if not auth:
        return None
    parts = auth.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    return parts[1]


def _get_token_from_request(request: Request) -> tuple[str | None, Literal["header", "cookie", "none"]]:
    token = _get_bearer_token(request)
    if token:
        return token, "header"
    cookie_token = request.cookies.get(ACCESS_TOKEN_COOKIE_NAME)
    if cookie_token:
        return cookie_token, "cookie"
    return None, "none"


def set_auth_cookies(response: Response, *, access_token: str, max_age_seconds: int) -> None:
    csrf_token = generate_csrf_token()
    cookie_kwargs = {
        "httponly": True,
        "secure": settings.COOKIE_SECURE,
        "samesite": "lax",
        "max_age": max_age_seconds,
        "path": "/",
    }
    if settings.COOKIE_DOMAIN:
        cookie_kwargs["domain"] = settings.COOKIE_DOMAIN

    response.set_cookie(ACCESS_TOKEN_COOKIE_NAME, access_token, **cookie_kwargs)

    csrf_cookie_kwargs = {
        "httponly": False,
        "secure": settings.COOKIE_SECURE,
        "samesite": "lax",
        "max_age": max_age_seconds,
        "path": "/",
    }
    if settings.COOKIE_DOMAIN:
        csrf_cookie_kwargs["domain"] = settings.COOKIE_DOMAIN
    response.set_cookie(CSRF_COOKIE_NAME, csrf_token, **csrf_cookie_kwargs)


async def get_current_user(
    request: Request,
    session: AsyncSession = Depends(get_async_session),
):
    token, source = _get_token_from_request(request)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")

    if source == "cookie" and request.method.upper() in {"POST", "PUT", "PATCH", "DELETE"}:
        validate_csrf(request)

    try:
        payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        subject = payload.get("sub")
        if not subject:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
        user_id = uuid.UUID(subject)
    except (JWTError, ValueError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    user = await get_user_by_id(session, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user


async def get_optional_user(request: Request, session: AsyncSession) -> User | None:
    try:
        return await get_current_user(request, session=session)  # type: ignore[arg-type]
    except HTTPException:
        return None


def require_roles(*roles: UserRole):
    async def _dependency(user=Depends(get_current_user)):
        if user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        return user

    return _dependency
