from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_async_session
from app.core.security import create_access_token, get_current_user, set_auth_cookies
from app.schemas.auth import OAuthLoginRequest, TokenResponse
from app.schemas.user import UserOut
from app.services.auth_service import fetch_oauth_profile, upsert_oauth_user


router = APIRouter()


@router.post("/login/oauth", response_model=TokenResponse)
async def login_oauth(payload: OAuthLoginRequest, response: Response, session: AsyncSession = Depends(get_async_session)):
    profile = await fetch_oauth_profile(payload.provider, code=payload.code, redirect_uri=payload.redirect_uri)
    user = await upsert_oauth_user(session, profile)

    token, expires_in = create_access_token(user_id=user.id, role=user.role)
    set_auth_cookies(response, access_token=token, max_age_seconds=expires_in)
    return TokenResponse(access_token=token, expires_in=expires_in, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
async def me(user=Depends(get_current_user)):
    return UserOut.model_validate(user)

