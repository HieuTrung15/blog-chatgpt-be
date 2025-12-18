from __future__ import annotations

import uuid

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.category import Category
from app.models.enums import PostStatus
from app.models.post import Post


async def get_post_by_id(session: AsyncSession, post_id: uuid.UUID) -> Post | None:
    result = await session.execute(
        sa.select(Post)
        .where(Post.id == post_id)
        .options(selectinload(Post.author), selectinload(Post.categories))
    )
    return result.scalar_one_or_none()


async def get_post_by_slug(session: AsyncSession, *, slug: str, include_drafts: bool) -> Post | None:
    stmt = (
        sa.select(Post)
        .where(Post.slug == slug)
        .options(selectinload(Post.author), selectinload(Post.categories))
    )
    if not include_drafts:
        stmt = stmt.where(Post.status == PostStatus.PUBLISHED)
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def list_posts(
    session: AsyncSession,
    *,
    page: int,
    page_size: int,
    include_drafts: bool,
    status: PostStatus | None = None,
    author_id: uuid.UUID | None = None,
    category_slug: str | None = None,
) -> tuple[list[Post], int]:
    stmt = sa.select(Post).options(selectinload(Post.author), selectinload(Post.categories))
    count_stmt = sa.select(sa.func.count(sa.distinct(Post.id)))

    if category_slug:
        stmt = stmt.join(Post.categories).where(Category.slug == category_slug)
        count_stmt = count_stmt.select_from(Post).join(Post.categories).where(Category.slug == category_slug)
    else:
        count_stmt = count_stmt.select_from(Post)

    if status is not None:
        stmt = stmt.where(Post.status == status)
        count_stmt = count_stmt.where(Post.status == status)
    elif not include_drafts:
        stmt = stmt.where(Post.status == PostStatus.PUBLISHED)
        count_stmt = count_stmt.where(Post.status == PostStatus.PUBLISHED)

    if author_id:
        stmt = stmt.where(Post.author_id == author_id)
        count_stmt = count_stmt.where(Post.author_id == author_id)

    if status is None and not include_drafts:
        stmt = stmt.order_by(Post.published_at.desc().nullslast(), Post.created_at.desc())
    else:
        stmt = stmt.order_by(Post.updated_at.desc(), Post.created_at.desc())

    total = int((await session.execute(count_stmt)).scalar_one())

    offset = (page - 1) * page_size
    stmt = stmt.offset(offset).limit(page_size)

    items = list((await session.execute(stmt)).scalars().unique().all())
    return items, total


async def slug_exists(session: AsyncSession, slug: str, *, exclude_post_id: uuid.UUID | None = None) -> bool:
    stmt = sa.select(sa.func.count()).select_from(Post).where(Post.slug == slug)
    if exclude_post_id:
        stmt = stmt.where(Post.id != exclude_post_id)
    return int((await session.execute(stmt)).scalar_one()) > 0


async def create_post(session: AsyncSession, post: Post) -> Post:
    session.add(post)
    await session.flush()
    return post


async def delete_post(session: AsyncSession, post: Post) -> None:
    await session.delete(post)
