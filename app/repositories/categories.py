from __future__ import annotations

import uuid

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.category import Category


async def list_categories(session: AsyncSession) -> list[Category]:
    result = await session.execute(sa.select(Category).order_by(Category.name.asc()))
    return list(result.scalars().all())


async def get_category_by_slug(session: AsyncSession, slug: str) -> Category | None:
    result = await session.execute(sa.select(Category).where(Category.slug == slug))
    return result.scalar_one_or_none()


async def get_categories_by_ids(session: AsyncSession, ids: list[uuid.UUID]) -> list[Category]:
    if not ids:
        return []
    result = await session.execute(sa.select(Category).where(Category.id.in_(ids)))
    return list(result.scalars().all())


async def create_category(session: AsyncSession, category: Category) -> Category:
    session.add(category)
    await session.flush()
    return category

