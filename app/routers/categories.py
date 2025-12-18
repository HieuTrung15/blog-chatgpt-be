from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_async_session
from app.core.security import require_roles
from app.models.enums import UserRole
from app.schemas.category import CategoryCreate, CategoryOut
from app.services.category_service import create_new_category, get_all_categories


router = APIRouter()


@router.get("", response_model=list[CategoryOut])
async def list_categories_endpoint(response: Response, session: AsyncSession = Depends(get_async_session)):
    response.headers.setdefault("Cache-Control", "public, max-age=300")
    categories = await get_all_categories(session)
    return [CategoryOut.model_validate(c) for c in categories]


@router.post("", response_model=CategoryOut)
async def create_category_endpoint(
    payload: CategoryCreate,
    session: AsyncSession = Depends(get_async_session),
    _user=Depends(require_roles(UserRole.ADMIN)),
):
    category = await create_new_category(session, name=payload.name)
    return CategoryOut.model_validate(category)
