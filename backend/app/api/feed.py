import asyncio
from typing import Literal

from fastapi import APIRouter, Cookie, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session_factory, get_db
from app.dependencies import require_active_user
from app.models.bookmark import Bookmark, BookmarkType
from app.models.user import User
from app.schemas.feed import UserEditItem
from app.services.feed_poller import _notify_channel
from app.services.mediawiki import MediaWikiClient
from app.services.redis_client import get_redis, prefixed_key
from app.services.session import SESSION_COOKIE, get_user_id_from_session
from app.services.wikis import resolve_allowed_wiki_url

router = APIRouter()


def _dedupe_edits(edits: list[UserEditItem]) -> list[UserEditItem]:
    seen: set[tuple[str, int]] = set()
    unique: list[UserEditItem] = []
    for edit in edits:
        key = (edit.wiki_url, edit.revid)
        if key in seen:
            continue
        seen.add(key)
        unique.append(edit)
    return unique


@router.get("/user-edits", response_model=list[UserEditItem])
async def watchlist_edits_feed(
    refresh: bool = Query(default=False),
    source: Literal["user", "article"] | None = Query(default=None),
    user: User = Depends(require_active_user),
    db: AsyncSession = Depends(get_db),
) -> list[UserEditItem]:
    result = await db.execute(
        select(Bookmark).where(
            Bookmark.user_id == user.id,
            Bookmark.bookmark_type.in_([BookmarkType.user, BookmarkType.article]),
        )
    )
    bookmarks = list(result.scalars().all())
    user_bookmarks = [b for b in bookmarks if b.bookmark_type == BookmarkType.user]
    article_bookmarks = [b for b in bookmarks if b.bookmark_type == BookmarkType.article]

    if refresh:
        redis = get_redis()
        for bookmark in user_bookmarks:
            await redis.delete(prefixed_key(f"contribs:{bookmark.wiki_url}:{bookmark.title}:20"))
        for bookmark in article_bookmarks:
            await redis.delete(prefixed_key(f"revisions:{bookmark.wiki_url}:{bookmark.target_id}:20"))

    edits: list[UserEditItem] = []

    articles_by_wiki: dict[str, list[str]] = {}
    for bookmark in article_bookmarks:
        articles_by_wiki.setdefault(bookmark.wiki_url, []).append(bookmark.target_id)

    for bookmark in user_bookmarks:
        client = MediaWikiClient(bookmark.wiki_url)
        edits.extend(await client.get_user_contribs(bookmark.title))

    for wiki_url, page_ids in articles_by_wiki.items():
        client = MediaWikiClient(wiki_url)
        edits.extend(await client.get_article_revisions(page_ids, refresh=refresh))

    edits = _dedupe_edits(edits)
    if source:
        edits = [edit for edit in edits if edit.source == source]
    edits.sort(key=lambda e: e.timestamp, reverse=True)
    return edits[:100]


@router.websocket("/ws")
async def feed_websocket(
    websocket: WebSocket,
    session_id: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> None:
    user_id = await get_user_id_from_session(session_id)
    if not user_id:
        await websocket.close(code=4401)
        return

    from app.models.user import UserStatus

    async with async_session_factory() as db:
        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if not user or user.status != UserStatus.active:
            await websocket.close(code=4403)
            return

    await websocket.accept()
    redis = get_redis()
    pubsub = redis.pubsub()
    channel = _notify_channel(user_id)
    await pubsub.subscribe(channel)

    try:
        await websocket.send_json({"type": "connected"})
        while True:
            message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
            if message and message.get("type") == "message":
                data = message.get("data")
                if isinstance(data, bytes):
                    data = data.decode()
                await websocket.send_text(data)
            await asyncio.sleep(0.2)
    except WebSocketDisconnect:
        pass
    finally:
        await pubsub.unsubscribe(channel)
        await pubsub.close()

@router.get("/diff")
async def get_diff(
    revid: int | None = Query(default=None),
    parent_revid: int | None = Query(default=None),
    fromrev: int | None = Query(default=None),
    torev: int | None = Query(default=None),
    wiki_url: str | None = Query(default=None),
    user: User = Depends(require_active_user),
) -> dict:
    from app.services.mediawiki import MediaWikiResolveError

    # Reject non-allowlisted wikis before any outbound MediaWiki request.
    resolved_wiki = resolve_allowed_wiki_url(wiki_url)
    client = MediaWikiClient(resolved_wiki)
    try:
        if revid is not None:
            return await client.get_diff_for_revid(revid, parent_revid=parent_revid)
        if fromrev is None or torev is None:
            raise HTTPException(status_code=400, detail="Provide revid or both fromrev and torev")
        return await client.get_diff(fromrev, torev)
    except MediaWikiResolveError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc