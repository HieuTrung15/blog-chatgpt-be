from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field

from app.schemas.user import UserOut


class OAuthProvider(str, Enum):
    google = "google"
    github = "github"
    facebook = "facebook"


class OAuthLoginRequest(BaseModel):
    provider: OAuthProvider
    code: str = Field(min_length=1)
    redirect_uri: str | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut

