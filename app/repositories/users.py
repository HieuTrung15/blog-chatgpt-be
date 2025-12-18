from __future__ import annotations

import uuid

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User


async def get_user_by_id(session: AsyncSession, user_id: uuid.UUID) -> User | None:
    result = await session.execute(sa.select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def get_user_by_email(session: AsyncSession, email: str) -> User | None:
    result = await session.execute(sa.select(User).where(User.email == email))
    return result.scalar_one_or_none()


async def get_user_by_provider(session: AsyncSession, *, provider: str, provider_id: str) -> User | None:
    result = await session.execute(
        sa.select(User).where(User.provider == provider).where(User.provider_id == provider_id)
    )
    return result.scalar_one_or_none()


async def create_user(session: AsyncSession, user: User) -> User:
    session.add(user)
    await session.flush()
    return user

