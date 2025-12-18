from __future__ import annotations

from enum import Enum


class UserRole(str, Enum):
    ADMIN = "ADMIN"
    AUTHOR = "AUTHOR"
    USER = "USER"


class PostStatus(str, Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
