from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import require_active_user
from app.models.user import User
from app.schemas.settings import UserSettingsResponse, UserSettingsUpdate
from app.services.wikis import resolve_allowed_wiki_url, supported_wiki_options

router = APIRouter()


@router.get("", response_model=UserSettingsResponse)
async def get_user_settings(user: User = Depends(require_active_user)) -> UserSettingsResponse:
    return UserSettingsResponse(
        wiki_url=user.wiki_url.rstrip("/"),
        locale=user.locale,
        supported_wikis=supported_wiki_options(),
    )


@router.patch("", response_model=UserSettingsResponse)
async def update_user_settings(
    payload: UserSettingsUpdate,
    user: User = Depends(require_active_user),
    db: AsyncSession = Depends(get_db),
) -> UserSettingsResponse:
    if payload.wiki_url is None and payload.locale is None:
        raise HTTPException(status_code=400, detail="No settings to update")

    if payload.wiki_url is not None:
        user.wiki_url = resolve_allowed_wiki_url(payload.wiki_url)

    if payload.locale is not None:
        user.locale = payload.locale

    await db.commit()
    await db.refresh(user)
    return UserSettingsResponse(
        wiki_url=user.wiki_url.rstrip("/"),
        locale=user.locale,
        supported_wikis=supported_wiki_options(),
    )
