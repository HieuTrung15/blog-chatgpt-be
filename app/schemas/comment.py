from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.user import UserPublic


class CommentCreate(BaseModel):
    content: str = Field(min_length=1, max_length=2000)


class CommentReplyCreate(BaseModel):
    content: str = Field(min_length=1, max_length=2000)


class CommentReplyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    content: str
    created_at: datetime
    updated_at: datetime
    user: UserPublic


class CommentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    content: str
    created_at: datetime
    updated_at: datetime
    user: UserPublic
    replies: list[CommentReplyOut] = Field(default_factory=list)


class PaginatedComments(BaseModel):
    items: list[CommentOut]
    total: int
    page: int
    page_size: int
