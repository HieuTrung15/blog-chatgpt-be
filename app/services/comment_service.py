from __future__ import annotations

import uuid
from datetime import datetime, timezone

import bleach
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.comment import Comment
from app.models.enums import PostStatus
from app.models.user import User
from app.repositories.comments import create_comment, get_comment_by_id, list_replies_for_roots, list_root_comments
from app.repositories.posts import get_post_by_id


def _sanitize_comment(text: str) -> str:
    cleaned = bleach.clean(text, tags=[], attributes={}, strip=True)
    return cleaned.strip()


async def list_comments_page(
    session: AsyncSession,
    *,
    post_id: uuid.UUID,
    page: int,
    page_size: int,
) -> tuple[list[Comment], list[Comment], int]:
    roots, total = await list_root_comments(session, post_id=post_id, page=page, page_size=page_size)
    replies = await list_replies_for_roots(session, root_ids=[c.id for c in roots])
    return roots, replies, total


async def create_root_comment(session: AsyncSession, *, post_id: uuid.UUID, actor: User, content: str) -> Comment:
    post = await get_post_by_id(session, post_id)
    if not post or post.status != PostStatus.PUBLISHED:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

    cleaned = _sanitize_comment(content)
    if not cleaned:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Comment is empty")

    comment = Comment(
        post_id=post_id,
        user_id=actor.id,
        parent_id=None,
        content=cleaned,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    await create_comment(session, comment)
    await session.commit()
    await session.refresh(comment)
    return comment


async def reply_to_comment(session: AsyncSession, *, parent_comment_id: uuid.UUID, actor: User, content: str) -> Comment:
    parent = await get_comment_by_id(session, parent_comment_id)
    if not parent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Comment not found")
    if parent.parent_id is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot reply to a reply")

    cleaned = _sanitize_comment(content)
    if not cleaned:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Comment is empty")

    comment = Comment(
        post_id=parent.post_id,
        user_id=actor.id,
        parent_id=parent.id,
        content=cleaned,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    await create_comment(session, comment)
    await session.commit()
    await session.refresh(comment)
    return comment

