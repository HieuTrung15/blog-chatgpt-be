from __future__ import annotations

import re

from slugify import slugify
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.posts import slug_exists as post_slug_exists


_DASHES = re.compile(r"-{2,}")


def slug_from_text(text: str) -> str:
    s = slugify(text, lowercase=True, max_length=120)
    s = _DASHES.sub("-", s).strip("-")
    return s or "item"


async def unique_post_slug(session: AsyncSession, base_slug: str) -> str:
    if not await post_slug_exists(session, base_slug):
        return base_slug
    for i in range(2, 10_000):
        candidate = f"{base_slug}-{i}"
        if not await post_slug_exists(session, candidate):
            return candidate
    raise RuntimeError("Unable to generate unique slug")

