import asyncio
import json
import logging
from collections import defaultdict

from sqlalchemy import select

from app.database import async_session_factory
from app.models.bookmark import Bookmark, BookmarkType
from app.models.user import User, UserStatus
from app.schemas.feed import UserEditItem
from app.services.mediawiki import MediaWikiClient
from app.services.redis_client import get_redis, prefixed_key

logger = logging.getLogger(__name__)

_SHUTDOWN_TIMEOUT_SECONDS = 5.0


def _last_revid_key(wiki_url: str, kind: str, target_id: str) -> str:
    return prefixed_key(f"poll:lastrevid:{wiki_url}:{kind}:{target_id}")


def _notify_channel(user_id: str) -> str:
    return prefixed_key(f"feed:notify:{user_id}")


class FeedPoller:
    def __init__(self, interval_seconds: int = 60) -> None:
        self.interval_seconds = interval_seconds
        self._task: asyncio.Task | None = None
        self._stop = asyncio.Event()

    async def start(self) -> None:
        if self._task is None:
            self._stop.clear()
            self._task = asyncio.create_task(self._run_loop())
            logger.info("Feed poller started (interval=%ss)", self.interval_seconds)

    async def stop(self) -> None:
        self._stop.set()
        if self._task:
            self._task.cancel()
            try:
                await asyncio.wait_for(self._task, timeout=_SHUTDOWN_TIMEOUT_SECONDS)
            except (asyncio.CancelledError, asyncio.TimeoutError):
                pass
            self._task = None
            logger.info("Feed poller stopped")

    async def _run_loop(self) -> None:
        try:
            await self._run_loop_body()
        except asyncio.CancelledError:
            raise

    async def _run_loop_body(self) -> None:
        while not self._stop.is_set():
            try:
                await self.poll_once()
            except Exception:
                logger.exception("Feed poller iteration failed")
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=self.interval_seconds)
            except asyncio.TimeoutError:
                pass

    async def poll_once(self) -> int:
        redis = get_redis()
        published = 0

        async with async_session_factory() as db:
            result = await db.execute(
                select(Bookmark)
                .join(Bookmark.owner)
                .where(User.status == UserStatus.active)
            )
            bookmarks = list(result.scalars().unique().all())

        user_targets: dict[tuple[str, str], set[str]] = defaultdict(set)
        article_targets: dict[tuple[str, str], set[str]] = defaultdict(set)

        for bookmark in bookmarks:
            if bookmark.bookmark_type == BookmarkType.user:
                user_targets[(bookmark.wiki_url, bookmark.title)].add(bookmark.user_id)
            elif bookmark.bookmark_type == BookmarkType.article:
                article_targets[(bookmark.wiki_url, bookmark.target_id)].add(bookmark.user_id)

        # Always bypass MediaWiki Redis cache so live notifications are not
        # delayed by CONTRIBS_CACHE_TTL / REVISIONS_CACHE_TTL (T431888).
        for (wiki_url, username), user_ids in user_targets.items():
            client = MediaWikiClient(wiki_url)
            edits = await client.get_user_contribs(username, limit=10, refresh=True)
            published += await self._publish_new_edits(
                redis, edits, user_ids, wiki_url, "user", username
            )

        for (wiki_url, page_id), user_ids in article_targets.items():
            client = MediaWikiClient(wiki_url)
            edits = await client.get_article_revisions([page_id], limit=10, refresh=True)
            published += await self._publish_new_edits(
                redis, edits, user_ids, wiki_url, "article", page_id
            )

        if published:
            logger.info("Feed poller published %s edit notifications", published)
        return published

    async def _publish_new_edits(
        self,
        redis,
        edits: list[UserEditItem],
        user_ids: set[str],
        wiki_url: str,
        kind: str,
        target_id: str,
    ) -> int:
        if not edits:
            return 0

        key = _last_revid_key(wiki_url, kind, target_id)
        last_revid = int(await redis.get(key) or 0)
        new_edits = [edit for edit in edits if edit.revid > last_revid]
        if not new_edits:
            return 0

        await redis.set(key, str(max(edit.revid for edit in new_edits)))
        count = 0
        for edit in new_edits:
            payload = json.dumps(edit.model_dump())
            for user_id in user_ids:
                await redis.publish(_notify_channel(user_id), payload)
                count += 1
        return count