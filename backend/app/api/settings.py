from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_db
from app.dependencies import require_active_user
from app.models.user import User
from app.schemas.settings import UserSettingsResponse, UserSettingsUpdate

router = APIRouter()


def _wiki_label(url: str) -> str:
    host = urlparse(url).netloc or url
    return host.replace(".wikipedia.org", "").replace(".", " ").title() or host


def _supported_wikis() -> list[dict[str, str]]:
    settings = get_settings()
    wikis = [settings.default_wiki_url, *settings.supported_wiki_list]
    seen: set[str] = set()
    result: list[dict[str, str]] = []
    for url in wikis:
        normalized = url.rstrip("/")
        if normalized in seen:
            continue
        seen.add(normalized)
        result.append({"url": normalized, "label": _wiki_label(normalized)})
    return result


@router.get("", response_model=UserSettingsResponse)
async def get_user_settings(user: User = Depends(require_active_user)) -> UserSettingsResponse:
    return UserSettingsResponse(
        wiki_url=user.wiki_url.rstrip("/"),
        locale=user.locale,
        supported_wikis=_supported_wikis(),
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
        wiki_url = payload.wiki_url.rstrip("/")
        allowed = {w["url"] for w in _supported_wikis()}
        if wiki_url not in allowed:
            raise HTTPException(status_code=400, detail="Wiki not in supported list")
        user.wiki_url = wiki_url

    if payload.locale is not None:
        user.locale = payload.locale

    await db.commit()
    await db.refresh(user)
    return UserSettingsResponse(
        wiki_url=user.wiki_url.rstrip("/"),
        locale=user.locale,
        supported_wikis=_supported_wikis(),
    )