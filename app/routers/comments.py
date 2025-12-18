from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_async_session
from app.core.limiter import enforce_comment_rate_limit
from app.core.security import get_current_user
from app.schemas.comment import (
    CommentCreate,
    CommentOut,
    CommentReplyCreate,
    CommentReplyOut,
    PaginatedComments,
)
from app.schemas.user import UserPublic
from app.services.comment_service import create_root_comment, list_comments_page, reply_to_comment


router = APIRouter()


@router.get("/posts/{post_id}/comments", response_model=PaginatedComments)
async def list_comments_endpoint(
    post_id: uuid.UUID,
    response: Response,
    session: AsyncSession = Depends(get_async_session),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50),
):
    response.headers.setdefault("Cache-Control", "public, max-age=60")
    roots, replies, total = await list_comments_page(session, post_id=post_id, page=page, page_size=page_size)

    replies_by_parent: dict[uuid.UUID, list] = {}
    for r in replies:
        if r.parent_id:
            replies_by_parent.setdefault(r.parent_id, []).append(r)

    items: list[CommentOut] = []
    for root in roots:
        items.append(
            CommentOut(
                id=root.id,
                content=root.content,
                created_at=root.created_at,
                updated_at=root.updated_at,
                user=UserPublic.model_validate(root.user),
                replies=[CommentReplyOut.model_validate(rep) for rep in replies_by_parent.get(root.id, [])],
            )
        )

    return PaginatedComments(items=items, total=total, page=page, page_size=page_size)


@router.post("/posts/{post_id}/comments", response_model=CommentOut)
async def create_comment_endpoint(
    post_id: uuid.UUID,
    payload: CommentCreate,
    request: Request,
    session: AsyncSession = Depends(get_async_session),
    user=Depends(get_current_user),
):
    enforce_comment_rate_limit(request, user_id=str(user.id))
    comment = await create_root_comment(session, post_id=post_id, actor=user, content=payload.content)
    return CommentOut(
        id=comment.id,
        content=comment.content,
        created_at=comment.created_at,
        updated_at=comment.updated_at,
        user=UserPublic.model_validate(user),
        replies=[],
    )


@router.post("/comments/{comment_id}/reply", response_model=CommentReplyOut)
async def reply_comment_endpoint(
    comment_id: uuid.UUID,
    payload: CommentReplyCreate,
    request: Request,
    session: AsyncSession = Depends(get_async_session),
    user=Depends(get_current_user),
):
    enforce_comment_rate_limit(request, user_id=str(user.id))
    comment = await reply_to_comment(session, parent_comment_id=comment_id, actor=user, content=payload.content)
    return CommentReplyOut(
        id=comment.id,
        content=comment.content,
        created_at=comment.created_at,
        updated_at=comment.updated_at,
        user=UserPublic.model_validate(user),
    )

