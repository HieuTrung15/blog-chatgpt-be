from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import PostStatus, UserRole
from app.models.post import Post
from app.models.user import User
from app.repositories.categories import get_categories_by_ids
from app.repositories.posts import create_post, delete_post, get_post_by_id, get_post_by_slug, list_posts
from app.services.slug_service import slug_from_text, unique_post_slug


async def list_posts_page(
    session: AsyncSession,
    *,
    page: int,
    page_size: int,
    include_drafts: bool,
    status: PostStatus | None,
    author_id: uuid.UUID | None,
    category_slug: str | None,
) -> tuple[list[Post], int]:
    return await list_posts(
        session,
        page=page,
        page_size=page_size,
        include_drafts=include_drafts,
        status=status,
        author_id=author_id,
        category_slug=category_slug,
    )


async def fetch_post_by_slug(
    session: AsyncSession,
    *,
    slug: str,
    include_drafts: bool,
) -> Post:
    post = await get_post_by_slug(session, slug=slug, include_drafts=include_drafts)
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")
    return post


async def create_new_post(
    session: AsyncSession,
    *,
    author: User,
    title: str,
    content: str,
    status_: PostStatus,
    category_ids: list[uuid.UUID],
) -> Post:
    base_slug = slug_from_text(title)
    slug = await unique_post_slug(session, base_slug)

    categories = await get_categories_by_ids(session, category_ids)
    if len(categories) != len(set(category_ids)):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="One or more categories not found")

    post = Post(
        title=title,
        slug=slug,
        content=content,
        author_id=author.id,
        status=status_,
        published_at=datetime.now(timezone.utc) if status_ == PostStatus.PUBLISHED else None,
        categories=categories,
    )
    await create_post(session, post)
    await session.commit()
    created = await get_post_by_id(session, post.id)
    if not created:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Post creation failed")
    return created


async def update_existing_post(
    session: AsyncSession,
    *,
    post_id: uuid.UUID,
    actor: User,
    title: str | None,
    content: str | None,
    status_: PostStatus | None,
    category_ids: list[uuid.UUID] | None,
) -> Post:
    post = await get_post_by_id(session, post_id)
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

    if actor.role != UserRole.ADMIN and post.author_id != actor.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot edit this post")

    if title is not None:
        post.title = title
    if content is not None:
        post.content = content

    if status_ is not None:
        post.status = status_
        if status_ == PostStatus.PUBLISHED:
            post.published_at = post.published_at or datetime.now(timezone.utc)
        else:
            post.published_at = None

    if category_ids is not None:
        categories = await get_categories_by_ids(session, category_ids)
        if len(categories) != len(set(category_ids)):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="One or more categories not found")
        post.categories = categories

    await session.commit()
    updated = await get_post_by_id(session, post.id)
    if not updated:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Post update failed")
    return updated


async def delete_existing_post(session: AsyncSession, *, post_id: uuid.UUID) -> None:
    post = await get_post_by_id(session, post_id)
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")
    await delete_post(session, post)
    await session.commit()
