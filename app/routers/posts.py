from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_async_session
from app.core.security import get_optional_user, require_roles
from app.models.enums import PostStatus, UserRole
from app.schemas.post import PaginatedPosts, PostCreate, PostListItem, PostOut, PostUpdate
from app.services.post_service import (
    create_new_post,
    delete_existing_post,
    fetch_post_by_slug,
    list_posts_page,
    update_existing_post,
)


router = APIRouter()


@router.get("", response_model=PaginatedPosts)
async def list_posts_endpoint(
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_async_session),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    category_slug: str | None = None,
    mine: bool = False,
    status_filter: PostStatus | None = Query(default=None, alias="status"),
):
    user = await get_optional_user(request, session)

    include_drafts = False
    author_id: uuid.UUID | None = None
    status_: PostStatus | None = status_filter

    if mine:
        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
        if user.role not in {UserRole.ADMIN, UserRole.AUTHOR}:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        include_drafts = True
        author_id = user.id
    else:
        include_drafts = False
        if status_ is None:
            status_ = PostStatus.PUBLISHED
        if status_ != PostStatus.PUBLISHED:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid status filter")
        response.headers.setdefault("Cache-Control", "public, max-age=60")

    items, total = await list_posts_page(
        session,
        page=page,
        page_size=page_size,
        include_drafts=include_drafts,
        status=status_,
        author_id=author_id,
        category_slug=category_slug,
    )

    return PaginatedPosts(
        items=[PostListItem.model_validate(p) for p in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{slug}", response_model=PostOut)
async def get_post_by_slug_endpoint(
    slug: str,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_async_session),
):
    user = await get_optional_user(request, session)
    include_drafts = bool(user and user.role in {UserRole.ADMIN, UserRole.AUTHOR})

    post = await fetch_post_by_slug(session, slug=slug, include_drafts=include_drafts)

    if post.status != PostStatus.PUBLISHED:
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")
        if user.role != UserRole.ADMIN and post.author_id != user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot access this post")
    else:
        response.headers.setdefault("Cache-Control", "public, max-age=60")

    return PostOut.model_validate(post)


@router.post("", response_model=PostOut)
async def create_post_endpoint(
    payload: PostCreate,
    session: AsyncSession = Depends(get_async_session),
    user=Depends(require_roles(UserRole.ADMIN, UserRole.AUTHOR)),
):
    post = await create_new_post(
        session,
        author=user,
        title=payload.title,
        content=payload.content,
        status_=payload.status,
        category_ids=payload.category_ids,
    )
    return PostOut.model_validate(post)


@router.put("/{post_id}", response_model=PostOut)
async def update_post_endpoint(
    post_id: uuid.UUID,
    payload: PostUpdate,
    session: AsyncSession = Depends(get_async_session),
    user=Depends(require_roles(UserRole.ADMIN, UserRole.AUTHOR)),
):
    post = await update_existing_post(
        session,
        post_id=post_id,
        actor=user,
        title=payload.title,
        content=payload.content,
        status_=payload.status,
        category_ids=payload.category_ids,
    )
    return PostOut.model_validate(post)


@router.delete("/{post_id}", status_code=204)
async def delete_post_endpoint(
    post_id: uuid.UUID,
    session: AsyncSession = Depends(get_async_session),
    _user=Depends(require_roles(UserRole.ADMIN)),
):
    await delete_existing_post(session, post_id=post_id)
    return Response(status_code=204)

