from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.security import utcnow
from app.database import get_db
from app.dependencies import require_active_user
from app.models.bookmark import Bookmark, BookmarkType
from app.models.collection import Collection

from app.models.user import User
from app.schemas.bookmark import BookmarkCreate, BookmarkResponse, BookmarkUpdate
from app.services.mediawiki import MediaWikiClient, MediaWikiResolveError
from app.services.wikis import resolve_allowed_wiki_url

router = APIRouter()


def _bookmark_response(bookmark: Bookmark) -> BookmarkResponse:
    return BookmarkResponse(
        id=bookmark.id,
        bookmark_type=bookmark.bookmark_type,
        wiki_url=bookmark.wiki_url,
        target_id=bookmark.target_id,
        target_url=bookmark.target_url,
        title=bookmark.title,
        tags=bookmark.tag_list,
        collection_ids=[c.id for c in bookmark.collections],
        created_at=bookmark.created_at,
        updated_at=bookmark.updated_at,
    )


async def _load_user_collections(
    db: AsyncSession, user: User, collection_ids: list[str]
) -> list[Collection]:
    if not collection_ids:
        return []
    result = await db.execute(
        select(Collection).where(Collection.id.in_(collection_ids), Collection.user_id == user.id)
    )
    collections = list(result.scalars().all())
    if len(collections) != len(set(collection_ids)):
        raise HTTPException(status_code=400, detail="One or more collections not found")
    return collections


@router.post("", response_model=BookmarkResponse, status_code=status.HTTP_201_CREATED)
async def create_bookmark(
    payload: BookmarkCreate,
    user: User = Depends(require_active_user),
    db: AsyncSession = Depends(get_db),
) -> BookmarkResponse:
    # Reject non-allowlisted wikis before any outbound MediaWiki request.
    wiki_url = resolve_allowed_wiki_url(payload.wiki_url)
    client = MediaWikiClient(wiki_url)

    try:
        if payload.bookmark_type == BookmarkType.user:
            resolved = await client.resolve_user(payload.query)
        elif payload.bookmark_type == BookmarkType.article:
            resolved = await client.resolve_article(payload.query)
        elif payload.bookmark_type == BookmarkType.edit:
            resolved = await client.resolve_revision(payload.query)
        else:
            raise HTTPException(status_code=400, detail="Unsupported bookmark type")
    except MediaWikiResolveError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    collections = await _load_user_collections(db, user, payload.collection_ids)
    bookmark = Bookmark(
        user_id=user.id,
        bookmark_type=payload.bookmark_type,
        wiki_url=wiki_url,
        target_id=resolved.target_id,
        target_url=resolved.target_url,
        title=resolved.title,
        collections=collections,
    )
    bookmark.set_tag_list(payload.tags)
    db.add(bookmark)
    await db.commit()

    result = await db.execute(
        select(Bookmark)
        .options(selectinload(Bookmark.collections))
        .where(Bookmark.id == bookmark.id)
    )
    return _bookmark_response(result.scalar_one())


@router.get("", response_model=list[BookmarkResponse])
async def list_bookmarks(
    bookmark_type: BookmarkType | None = Query(default=None, alias="type"),
    collection_id: str | None = Query(default=None),
    tag: str | None = Query(default=None),
    q: str | None = Query(default=None),
    user: User = Depends(require_active_user),
    db: AsyncSession = Depends(get_db),
) -> list[BookmarkResponse]:
    stmt = (
        select(Bookmark)
        .options(selectinload(Bookmark.collections))
        .where(Bookmark.user_id == user.id)
        .order_by(Bookmark.created_at.desc())
    )
    if bookmark_type:
        stmt = stmt.where(Bookmark.bookmark_type == bookmark_type)
    if q:
        stmt = stmt.where(Bookmark.title.ilike(f"%{q}%"))
    if collection_id:
        stmt = stmt.join(Bookmark.collections).where(Collection.id == collection_id)
    if tag:
        escaped = tag.replace("\\", "\\\\").replace('"', '\\"')
        stmt = stmt.where(Bookmark.tags.like(f'%"{escaped}"%'))

    result = await db.execute(stmt)
    return [_bookmark_response(b) for b in result.scalars().unique().all()]


@router.get("/{bookmark_id}", response_model=BookmarkResponse)
async def get_bookmark(
    bookmark_id: str,
    user: User = Depends(require_active_user),
    db: AsyncSession = Depends(get_db),
) -> BookmarkResponse:
    result = await db.execute(
        select(Bookmark)
        .options(selectinload(Bookmark.collections))
        .where(Bookmark.id == bookmark_id, Bookmark.user_id == user.id)
    )
    bookmark = result.scalar_one_or_none()
    if not bookmark:
        raise HTTPException(status_code=404, detail="Bookmark not found")
    return _bookmark_response(bookmark)


@router.patch("/{bookmark_id}", response_model=BookmarkResponse)
async def update_bookmark(
    bookmark_id: str,
    payload: BookmarkUpdate,
    user: User = Depends(require_active_user),
    db: AsyncSession = Depends(get_db),
) -> BookmarkResponse:
    result = await db.execute(
        select(Bookmark)
        .options(selectinload(Bookmark.collections))
        .where(Bookmark.id == bookmark_id, Bookmark.user_id == user.id)
    )
    bookmark = result.scalar_one_or_none()
    if not bookmark:
        raise HTTPException(status_code=404, detail="Bookmark not found")

    if payload.tags is not None:
        bookmark.set_tag_list(payload.tags)
    if payload.collection_ids is not None:
        bookmark.collections = await _load_user_collections(db, user, payload.collection_ids)
    bookmark.updated_at = utcnow()
    await db.commit()
    await db.refresh(bookmark, attribute_names=["collections"])
    return _bookmark_response(bookmark)


@router.delete("/{bookmark_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_bookmark(
    bookmark_id: str,
    user: User = Depends(require_active_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    result = await db.execute(
        select(Bookmark).where(Bookmark.id == bookmark_id, Bookmark.user_id == user.id)
    )
    bookmark = result.scalar_one_or_none()
    if not bookmark:
        raise HTTPException(status_code=404, detail="Bookmark not found")
    await db.delete(bookmark)
    await db.commit()