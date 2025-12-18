from __future__ import annotations

import uuid

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.comment import Comment


async def get_comment_by_id(session: AsyncSession, comment_id: uuid.UUID) -> Comment | None:
    result = await session.execute(
        sa.select(Comment).where(Comment.id == comment_id).options(selectinload(Comment.user))
    )
    return result.scalar_one_or_none()


async def list_root_comments(
    session: AsyncSession,
    *,
    post_id: uuid.UUID,
    page: int,
    page_size: int,
) -> tuple[list[Comment], int]:
    base = sa.select(Comment).where(Comment.post_id == post_id).where(Comment.parent_id.is_(None))
    count_stmt = (
        sa.select(sa.func.count())
        .select_from(Comment)
        .where(Comment.post_id == post_id)
        .where(Comment.parent_id.is_(None))
    )
    total = int((await session.execute(count_stmt)).scalar_one())

    stmt = (
        base.options(selectinload(Comment.user))
        .order_by(Comment.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = list((await session.execute(stmt)).scalars().all())
    return items, total


async def list_replies_for_roots(session: AsyncSession, *, root_ids: list[uuid.UUID]) -> list[Comment]:
    if not root_ids:
        return []
    stmt = (
        sa.select(Comment)
        .where(Comment.parent_id.in_(root_ids))
        .options(selectinload(Comment.user))
        .order_by(Comment.created_at.asc())
    )
    return list((await session.execute(stmt)).scalars().all())


async def create_comment(session: AsyncSession, comment: Comment) -> Comment:
    session.add(comment)
    await session.flush()
    return comment

