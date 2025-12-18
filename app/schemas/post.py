from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import PostStatus
from app.schemas.category import CategoryOut
from app.schemas.user import UserPublic


class PostCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    content: str = Field(min_length=1)
    status: PostStatus = PostStatus.DRAFT
    category_ids: list[UUID] = Field(default_factory=list)


class PostUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    content: str | None = Field(default=None, min_length=1)
    status: PostStatus | None = None
    category_ids: list[UUID] | None = None


class PostListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    slug: str
    status: PostStatus
    created_at: datetime
    updated_at: datetime
    published_at: datetime | None = None
    author: UserPublic
    categories: list[CategoryOut] = Field(default_factory=list)


class PostOut(PostListItem):
    content: str


class PaginatedPosts(BaseModel):
    items: list[PostListItem]
    total: int
    page: int
    page_size: int
