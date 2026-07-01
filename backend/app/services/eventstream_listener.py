"""Wikimedia EventStreams listener — filters recentchange for bookmarked targets."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections import defaultdict
from urllib.parse import urlparse

import httpcore
import httpx
from sqlalchemy import select

from app.config import get_settings
from app.database import async_session_factory
import app.models  # noqa: F401 — register all ORM mappers
from app.models.bookmark import Bookmark, BookmarkType
from app.models.user import User, UserStatus
from app.schemas.feed import UserEditItem
from app.services.feed_poller import _last_revid_key, _notify_channel
from app.services.redis_client import get_redis

logger = logging.getLogger(__name__)


def _is_expected_stream_disconnect(exc: BaseException) -> bool:
    """Wikimedia EventStreams closes idle connections; clients must reconnect."""
    return isinstance(exc, (httpx.RemoteProtocolError, httpcore.RemoteProtocolError))


def _domain_from_wiki_url(wiki_url: str) -> str:
    return urlparse(wiki_url).netloc


def _parse_stream_line(line: str) -> dict | None:
    """Parse v2 NDJSON or legacy SSE ``data:`` lines from EventStreams."""
    stripped = line.strip()
    if not stripped:
        return None
    if stripped.startswith("data:"):
        stripped = stripped[5:].strip()
    if not stripped.startswith("{"):
        return None
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        return None


_SHUTDOWN_TIMEOUT_SECONDS = 5.0


class EventStreamListener:
    def __init__(self) -> None:
        self._task: asyncio.Task | None = None
        self._stop = asyncio.Event()
        self._stream_response: httpx.Response | None = None
        self._user_watches: dict[tuple[str, str], set[str]] = {}
        self._article_watches: dict[tuple[str, str], set[str]] = {}
        self._article_title_watches: dict[tuple[str, str], set[str]] = {}
        self._cache_at: float = 0.0

    async def start(self) -> None:
        if self._task is None:
            self._stop.clear()
            self._task = asyncio.create_task(self._run_loop())
            logger.info("EventStreams listener started")

    async def stop(self) -> None:
        self._stop.set()
        await self._close_active_stream()
        if self._task:
            self._task.cancel()
            try:
                await asyncio.wait_for(self._task, timeout=_SHUTDOWN_TIMEOUT_SECONDS)
            except (asyncio.CancelledError, asyncio.TimeoutError):
                pass
            self._task = None
            logger.info("EventStreams listener stopped")

    async def _close_active_stream(self) -> None:
        response = self._stream_response
        if response is None:
            return
        self._stream_response = None
        try:
            await response.aclose()
        except Exception:
            pass

    async def _run_loop(self) -> None:
        settings = get_settings()
        headers = {
            "User-Agent": settings.user_agent,
            "Accept": "application/json",
        }
        while not self._stop.is_set():
            try:
                await self._refresh_watch_cache()
                async with httpx.AsyncClient(timeout=None, headers=headers) as client:
                    async with client.stream("GET", settings.eventstreams_url) as response:
                        response.raise_for_status()
                        self._stream_response = response
                        logger.info("EventStreams connected (%s)", response.status_code)
                        try:
                            async for line in response.aiter_lines():
                                if self._stop.is_set():
                                    break
                                event = _parse_stream_line(line)
                                if event is None:
                                    continue
                                await self._handle_event(event)
                                if time.monotonic() - self._cache_at > 300:
                                    await self._refresh_watch_cache()
                        finally:
                            if self._stream_response is response:
                                self._stream_response = None
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                if _is_expected_stream_disconnect(exc):
                    logger.info("EventStreams disconnected (server closed stream); reconnecting in 10s")
                else:
                    logger.exception("EventStreams connection error; reconnecting in 10s")
                try:
                    await asyncio.wait_for(self._stop.wait(), timeout=10.0)
                except asyncio.TimeoutError:
                    pass

    async def _refresh_watch_cache(self) -> None:
        user_watches: dict[tuple[str, str], set[str]] = defaultdict(set)
        article_watches: dict[tuple[str, str], set[str]] = defaultdict(set)
        article_title_watches: dict[tuple[str, str], set[str]] = defaultdict(set)

        async with async_session_factory() as db:
            result = await db.execute(
                select(Bookmark)
                .join(Bookmark.owner)
                .where(User.status == UserStatus.active)
            )
            bookmarks = list(result.scalars().unique().all())

        for bookmark in bookmarks:
            domain = _domain_from_wiki_url(bookmark.wiki_url)
            if bookmark.bookmark_type == BookmarkType.user:
                user_watches[(domain, bookmark.title.lower())].add(bookmark.user_id)
            elif bookmark.bookmark_type == BookmarkType.article:
                article_watches[(domain, bookmark.target_id)].add(bookmark.user_id)
                article_title_watches[(domain, bookmark.title.lower())].add(bookmark.user_id)

        self._user_watches = user_watches
        self._article_watches = article_watches
        self._article_title_watches = article_title_watches
        self._cache_at = time.monotonic()

    async def _handle_event(self, event: dict) -> None:
        if event.get("type") not in ("edit", "new"):
            return

        meta = event.get("meta") or {}
        domain = meta.get("domain") or ""
        if not domain:
            return

        wiki_url = f"https://{domain}"
        revision = event.get("revision") or {}
        new_revid = revision.get("new")
        old_revid = revision.get("old")
        if not new_revid:
            return

        username = event.get("user") or ""
        title = event.get("title") or ""
        page_id = event.get("page_id")
        if page_id is not None:
            page_id = str(page_id)

        length = event.get("length") or {}
        sizechange = None
        if length.get("old") is not None and length.get("new") is not None:
            sizechange = length["new"] - length["old"]

        timestamp = meta.get("dt") or event.get("timestamp") or ""
        if isinstance(timestamp, (int, float)):
            from datetime import datetime, timezone

            timestamp = datetime.fromtimestamp(timestamp, tz=timezone.utc).isoformat()

        edit = UserEditItem(
            revid=int(new_revid),
            username=username,
            title=title,
            timestamp=str(timestamp),
            comment=event.get("comment") or "",
            sizechange=sizechange,
            wiki_url=wiki_url,
            diff_url=f"{wiki_url}/w/index.php?diff={new_revid}&oldid=prev",
            source="user",
            page_id=page_id,
            parent_revid=int(old_revid) if old_revid else None,
        )

        redis = get_redis()
        notified: set[str] = set()

        user_ids = self._user_watches.get((domain, username.lower()), set())
        if user_ids:
            edit.source = "user"
            notified |= await self._publish(redis, edit, user_ids, wiki_url, "user", username)

        article_ids: set[str] = set()
        article_target = page_id
        if page_id:
            article_ids = self._article_watches.get((domain, page_id), set())
        if not article_ids and title:
            article_ids = self._article_title_watches.get((domain, title.lower()), set())
            article_target = title
        if article_ids:
            article_edit = edit.model_copy(update={"source": "article", "page_id": page_id})
            notified |= await self._publish(
                redis,
                article_edit,
                article_ids,
                wiki_url,
                "article",
                article_target or title,
            )

        if notified:
            logger.info("EventStreams notified %s user(s) for rev %s on %s", len(notified), new_revid, domain)

    async def _publish(
        self,
        redis,
        edit: UserEditItem,
        user_ids: set[str],
        wiki_url: str,
        kind: str,
        target_id: str,
    ) -> set[str]:
        key = _last_revid_key(wiki_url, kind, target_id)
        last_revid = int(await redis.get(key) or 0)
        if edit.revid <= last_revid:
            return set()

        await redis.set(key, str(edit.revid))
        payload = json.dumps(edit.model_dump())
        notified: set[str] = set()
        for user_id in user_ids:
            await redis.publish(_notify_channel(user_id), payload)
            notified.add(user_id)
        return notified