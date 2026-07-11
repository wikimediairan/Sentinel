"""T431888: MediaWiki contrib/revision cache respects refresh=True."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, patch

import pytest

from app.schemas.feed import UserEditItem
from app.services.mediawiki import MediaWikiClient


def _contrib_api_payload(revid: int = 200) -> dict:
    return {
        "query": {
            "usercontribs": [
                {
                    "revid": revid,
                    "user": "Editor",
                    "title": "Page",
                    "timestamp": "2026-07-11T12:00:00Z",
                    "comment": "new",
                    "sizechange": 1,
                }
            ]
        }
    }


def _revision_api_payload(page_id: str = "99", revid: int = 300) -> dict:
    return {
        "query": {
            "pages": {
                page_id: {
                    "pageid": int(page_id),
                    "title": "Article",
                    "revisions": [
                        {
                            "revid": revid,
                            "user": "Editor",
                            "timestamp": "2026-07-11T12:00:00Z",
                            "comment": "new",
                            "size": 10,
                            "parentid": revid - 1,
                        }
                    ],
                }
            }
        }
    }


@pytest.mark.asyncio
async def test_get_user_contribs_uses_cache_without_refresh():
    stale = [
        UserEditItem(
            revid=100,
            username="Editor",
            title="Page",
            timestamp="2026-07-01T00:00:00Z",
            comment="stale",
            wiki_url="https://fa.wikipedia.org",
            diff_url="https://fa.wikipedia.org/w/index.php?diff=100&oldid=prev",
            source="user",
        ).model_dump()
    ]
    redis = AsyncMock()
    redis.get = AsyncMock(return_value=json.dumps(stale))
    redis.delete = AsyncMock()
    redis.setex = AsyncMock()

    client = MediaWikiClient("https://fa.wikipedia.org")
    client._get = AsyncMock(return_value=_contrib_api_payload(revid=200))

    with patch("app.services.mediawiki.get_redis", return_value=redis):
        items = await client.get_user_contribs("Editor", limit=10, refresh=False)

    assert len(items) == 1
    assert items[0].revid == 100
    client._get.assert_not_awaited()
    redis.delete.assert_not_awaited()


@pytest.mark.asyncio
async def test_get_user_contribs_refresh_bypasses_cache():
    stale = [
        UserEditItem(
            revid=100,
            username="Editor",
            title="Page",
            timestamp="2026-07-01T00:00:00Z",
            comment="stale",
            wiki_url="https://fa.wikipedia.org",
            diff_url="https://fa.wikipedia.org/w/index.php?diff=100&oldid=prev",
            source="user",
        ).model_dump()
    ]
    redis = AsyncMock()
    redis.get = AsyncMock(return_value=json.dumps(stale))
    redis.delete = AsyncMock()
    redis.setex = AsyncMock()

    client = MediaWikiClient("https://fa.wikipedia.org")
    client._get = AsyncMock(return_value=_contrib_api_payload(revid=200))

    with (
        patch("app.services.mediawiki.get_redis", return_value=redis),
        patch("app.services.mediawiki.asyncio.sleep", new_callable=AsyncMock),
    ):
        items = await client.get_user_contribs("Editor", limit=10, refresh=True)

    assert len(items) == 1
    assert items[0].revid == 200
    redis.delete.assert_awaited()
    client._get.assert_awaited_once()
    redis.setex.assert_awaited()


@pytest.mark.asyncio
async def test_get_article_revisions_refresh_bypasses_cache():
    stale = [
        UserEditItem(
            revid=100,
            username="Editor",
            title="Article",
            timestamp="2026-07-01T00:00:00Z",
            comment="stale",
            wiki_url="https://fa.wikipedia.org",
            diff_url="https://fa.wikipedia.org/w/index.php?diff=100&oldid=prev",
            source="article",
            page_id="99",
            parent_revid=99,
        ).model_dump()
    ]
    store: dict[str, str] = {"any": json.dumps(stale)}

    async def _get(_key: str):
        # After refresh delete, key is gone; return only if still present.
        if not store:
            return None
        return store.get("any")

    async def _delete(_key: str):
        store.clear()

    redis = AsyncMock()
    redis.get = AsyncMock(side_effect=_get)
    redis.delete = AsyncMock(side_effect=_delete)
    redis.setex = AsyncMock()

    client = MediaWikiClient("https://fa.wikipedia.org")
    client._get = AsyncMock(return_value=_revision_api_payload(page_id="99", revid=300))

    with patch("app.services.mediawiki.get_redis", return_value=redis):
        items = await client.get_article_revisions(["99"], limit=10, refresh=True)

    assert len(items) == 1
    assert items[0].revid == 300
    redis.delete.assert_awaited()
    client._get.assert_awaited_once()
