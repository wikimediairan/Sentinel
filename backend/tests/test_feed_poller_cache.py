"""T431888: Feed poller always requests fresh MediaWiki data."""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.security import utcnow
from app.models.bookmark import Bookmark, BookmarkType
from app.schemas.feed import UserEditItem
from app.services.feed_poller import FeedPoller


def _edit(*, revid: int, source: str = "user") -> UserEditItem:
    return UserEditItem(
        revid=revid,
        username="Editor",
        title="Page",
        timestamp="2026-07-11T12:00:00Z",
        comment="edit",
        wiki_url="https://fa.wikipedia.org",
        diff_url=f"https://fa.wikipedia.org/w/index.php?diff={revid}",
        source=source,
        page_id="99" if source == "article" else None,
    )


@pytest.mark.asyncio
async def test_poll_once_passes_refresh_true(db_session, active_user):
    user_bm = Bookmark(
        id=str(uuid.uuid4()),
        user_id=active_user.id,
        bookmark_type=BookmarkType.user,
        wiki_url="https://fa.wikipedia.org",
        target_id="1",
        target_url="https://fa.wikipedia.org/wiki/User:Editor",
        title="Editor",
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    article_bm = Bookmark(
        id=str(uuid.uuid4()),
        user_id=active_user.id,
        bookmark_type=BookmarkType.article,
        wiki_url="https://fa.wikipedia.org",
        target_id="99",
        target_url="https://fa.wikipedia.org/wiki/Article",
        title="Article",
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    db_session.add_all([user_bm, article_bm])
    await db_session.commit()

    redis = MagicMock()
    redis.get = AsyncMock(return_value=None)
    redis.set = AsyncMock()
    redis.publish = AsyncMock()

    mw = MagicMock()
    mw.get_user_contribs = AsyncMock(return_value=[_edit(revid=10, source="user")])
    mw.get_article_revisions = AsyncMock(return_value=[_edit(revid=20, source="article")])

    with (
        patch("app.services.feed_poller.async_session_factory") as session_factory,
        patch("app.services.feed_poller.get_redis", return_value=redis),
        patch("app.services.feed_poller.MediaWikiClient", return_value=mw),
    ):
        # Reuse the real test session via a simple async context manager.
        class _Ctx:
            async def __aenter__(self_inner):
                return db_session

            async def __aexit__(self_inner, *args):
                return None

        session_factory.return_value = _Ctx()

        poller = FeedPoller(interval_seconds=60)
        published = await poller.poll_once()

    assert published == 2
    mw.get_user_contribs.assert_awaited_once_with("Editor", limit=10, refresh=True)
    mw.get_article_revisions.assert_awaited_once_with(["99"], limit=10, refresh=True)
