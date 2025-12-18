from fastapi import APIRouter

from app.routers import auth, categories, comments, posts

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(posts.router, prefix="/posts", tags=["posts"])
api_router.include_router(comments.router, tags=["comments"])
api_router.include_router(categories.router, prefix="/categories", tags=["categories"])
