from __future__ import annotations

import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.enums import PostStatus
from app.models.post_categories import post_categories


class Post(Base):
    __tablename__ = "posts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(sa.String(300), nullable=False)
    slug: Mapped[str] = mapped_column(sa.String(350), unique=True, nullable=False)
    content: Mapped[str] = mapped_column(sa.Text, nullable=False)
    author_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False, index=True)
    status: Mapped[PostStatus] = mapped_column(
        sa.Enum(PostStatus, name="post_status", values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        default=PostStatus.DRAFT,
        server_default=sa.text("'draft'"),
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.func.now()
    )
    published_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True, index=True)

    author: Mapped["User"] = relationship(back_populates="posts")
    categories: Mapped[list["Category"]] = relationship(secondary=post_categories, back_populates="posts")
    comments: Mapped[list["Comment"]] = relationship(back_populates="post")
