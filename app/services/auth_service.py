from __future__ import annotations

from dataclasses import dataclass

import httpx
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.enums import UserRole
from app.models.user import User
from app.repositories.users import create_user, get_user_by_email, get_user_by_provider
from app.schemas.auth import OAuthProvider


@dataclass(frozen=True)
class OAuthProfile:
    provider: str
    provider_id: str
    email: str
    name: str
    avatar_url: str | None


async def _google_profile(code: str, redirect_uri: str | None) -> OAuthProfile:
    if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Google OAuth not configured")

    ru = redirect_uri or settings.GOOGLE_REDIRECT_URI
    if not ru:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="redirect_uri required")

    async with httpx.AsyncClient(timeout=10) as client:
        token_resp = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "code": code,
                "grant_type": "authorization_code",
                "redirect_uri": ru,
            },
        )
        if token_resp.status_code >= 400:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="OAuth exchange failed")
        token = token_resp.json().get("access_token")
        if not token:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="OAuth exchange failed")

        userinfo_resp = await client.get(
            "https://openidconnect.googleapis.com/v1/userinfo", headers={"Authorization": f"Bearer {token}"}
        )
        if userinfo_resp.status_code >= 400:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="OAuth userinfo failed")
        data = userinfo_resp.json()
        email = data.get("email")
        sub = data.get("sub")
        name = data.get("name") or data.get("given_name") or "User"
        avatar = data.get("picture")
        if not email or not sub:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="OAuth userinfo incomplete")
        return OAuthProfile(provider="google", provider_id=str(sub), email=email, name=name, avatar_url=avatar)


async def _github_profile(code: str, redirect_uri: str | None) -> OAuthProfile:
    if not settings.GITHUB_CLIENT_ID or not settings.GITHUB_CLIENT_SECRET:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="GitHub OAuth not configured")

    ru = redirect_uri or settings.GITHUB_REDIRECT_URI
    async with httpx.AsyncClient(timeout=10) as client:
        token_resp = await client.post(
            "https://github.com/login/oauth/access_token",
            headers={"Accept": "application/json"},
            data={
                "client_id": settings.GITHUB_CLIENT_ID,
                "client_secret": settings.GITHUB_CLIENT_SECRET,
                "code": code,
                "redirect_uri": ru,
            },
        )
        if token_resp.status_code >= 400:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="OAuth exchange failed")
        token = token_resp.json().get("access_token")
        if not token:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="OAuth exchange failed")

        headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
        user_resp = await client.get("https://api.github.com/user", headers=headers)
        if user_resp.status_code >= 400:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="OAuth userinfo failed")
        user = user_resp.json()
        provider_id = str(user.get("id"))
        name = user.get("name") or user.get("login") or "User"
        avatar = user.get("avatar_url")

        emails_resp = await client.get("https://api.github.com/user/emails", headers=headers)
        email = None
        if emails_resp.status_code < 400:
            emails = emails_resp.json()
            if isinstance(emails, list):
                for item in emails:
                    if item.get("primary") and item.get("verified"):
                        email = item.get("email")
                        break
                if not email and emails:
                    email = emails[0].get("email")
        if not email or not provider_id:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="OAuth userinfo incomplete")
        return OAuthProfile(provider="github", provider_id=provider_id, email=email, name=name, avatar_url=avatar)


async def _facebook_profile(code: str, redirect_uri: str | None) -> OAuthProfile:
    if not settings.FACEBOOK_CLIENT_ID or not settings.FACEBOOK_CLIENT_SECRET:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Facebook OAuth not configured")

    ru = redirect_uri or settings.FACEBOOK_REDIRECT_URI
    if not ru:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="redirect_uri required")

    async with httpx.AsyncClient(timeout=10) as client:
        token_resp = await client.get(
            "https://graph.facebook.com/v20.0/oauth/access_token",
            params={
                "client_id": settings.FACEBOOK_CLIENT_ID,
                "client_secret": settings.FACEBOOK_CLIENT_SECRET,
                "redirect_uri": ru,
                "code": code,
            },
        )
        if token_resp.status_code >= 400:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="OAuth exchange failed")
        token = token_resp.json().get("access_token")
        if not token:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="OAuth exchange failed")

        me_resp = await client.get(
            "https://graph.facebook.com/me",
            params={"fields": "id,name,email,picture", "access_token": token},
        )
        if me_resp.status_code >= 400:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="OAuth userinfo failed")
        data = me_resp.json()
        provider_id = str(data.get("id"))
        email = data.get("email")
        name = data.get("name") or "User"
        avatar = None
        picture = data.get("picture")
        if isinstance(picture, dict):
            avatar = (picture.get("data") or {}).get("url")
        if not email or not provider_id:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="OAuth userinfo incomplete")
        return OAuthProfile(provider="facebook", provider_id=provider_id, email=email, name=name, avatar_url=avatar)


async def fetch_oauth_profile(provider: OAuthProvider, *, code: str, redirect_uri: str | None) -> OAuthProfile:
    if provider == OAuthProvider.google:
        return await _google_profile(code, redirect_uri)
    if provider == OAuthProvider.github:
        return await _github_profile(code, redirect_uri)
    if provider == OAuthProvider.facebook:
        return await _facebook_profile(code, redirect_uri)
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported provider")


async def upsert_oauth_user(session: AsyncSession, profile: OAuthProfile) -> User:
    by_provider = await get_user_by_provider(session, provider=profile.provider, provider_id=profile.provider_id)
    if by_provider:
        by_provider.email = profile.email
        by_provider.name = profile.name
        by_provider.avatar_url = profile.avatar_url
        await session.commit()
        await session.refresh(by_provider)
        return by_provider

    by_email = await get_user_by_email(session, profile.email)
    if by_email:
        by_email.provider = profile.provider
        by_email.provider_id = profile.provider_id
        by_email.name = profile.name or by_email.name
        by_email.avatar_url = profile.avatar_url or by_email.avatar_url
        await session.commit()
        await session.refresh(by_email)
        return by_email

    user = User(
        email=profile.email,
        name=profile.name,
        avatar_url=profile.avatar_url,
        role=UserRole.USER,
        provider=profile.provider,
        provider_id=profile.provider_id,
    )
    await create_user(session, user)
    await session.commit()
    await session.refresh(user)
    return user

