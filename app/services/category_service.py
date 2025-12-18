from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.category import Category
from app.repositories.categories import create_category, get_category_by_slug, list_categories
from app.services.slug_service import slug_from_text


async def get_all_categories(session: AsyncSession) -> list[Category]:
    return await list_categories(session)


async def create_new_category(session: AsyncSession, *, name: str) -> Category:
    slug = slug_from_text(name)
    existing = await get_category_by_slug(session, slug)
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Category slug already exists")

    category = Category(name=name, slug=slug)
    await create_category(session, category)
    await session.commit()
    await session.refresh(category)
    return category

