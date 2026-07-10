import uuid

import pytest
from unittest.mock import AsyncMock, patch

from app.core.security import utcnow
from app.models.bookmark import Bookmark, BookmarkType
from app.schemas.feed import UserEditItem


def _sample_edit(*, source: str = "user", revid: int = 100) -> UserEditItem:
    return UserEditItem(
        revid=revid,
        username="Editor",
        title="Test page",
        timestamp="2026-06-30T12:00:00Z",
        comment="test edit",
        wiki_url="https://fa.wikipedia.org",
        diff_url="https://fa.wikipedia.org/w/index.php?diff=100",
        source=source,
    )


@pytest.mark.asyncio
async def test_user_edits_from_bookmarks(user_client, db_session, active_user):
    bookmark = Bookmark(
        id=str(uuid.uuid4()),
        user_id=active_user.id,
        bookmark_type=BookmarkType.user,
        wiki_url="https://fa.wikipedia.org",
        target_id="42",
        target_url="https://fa.wikipedia.org/wiki/User:Editor",
        title="Editor",
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    db_session.add(bookmark)
    await db_session.commit()

    with patch("app.api.feed.MediaWikiClient") as mock_client:
        instance = mock_client.return_value
        instance.get_user_contribs = AsyncMock(return_value=[_sample_edit()])
        instance.get_article_revisions = AsyncMock(return_value=[])

        response = await user_client.get("/api/feed/user-edits")

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["revid"] == 100
    assert data[0]["source"] == "user"


@pytest.mark.asyncio
async def test_user_edits_source_filter(user_client, db_session, active_user):
    user_bm = Bookmark(
        id=str(uuid.uuid4()),
        user_id=active_user.id,
        bookmark_type=BookmarkType.user,
        wiki_url="https://fa.wikipedia.org",
        target_id="1",
        target_url="https://fa.wikipedia.org/wiki/User:U",
        title="U",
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

    with patch("app.api.feed.MediaWikiClient") as mock_client:
        instance = mock_client.return_value
        instance.get_user_contribs = AsyncMock(return_value=[_sample_edit(source="user", revid=1)])
        instance.get_article_revisions = AsyncMock(
            return_value=[_sample_edit(source="article", revid=2)]
        )

        response = await user_client.get("/api/feed/user-edits?source=article")

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["source"] == "article"


@pytest.mark.asyncio
async def test_get_diff_rejects_unsupported_wiki(user_client):
    """T431887: non-allowlisted wiki_url must 400 before MediaWiki is called."""
    with patch("app.api.feed.MediaWikiClient") as mock_client:
        response = await user_client.get(
            "/api/feed/diff",
            params={
                "revid": 100,
                "wiki_url": "https://not-a-real-wiki.example.org",
            },
        )

    assert response.status_code == 400
    assert "supported" in response.json()["detail"].lower()
    mock_client.assert_not_called()


@pytest.mark.asyncio
async def test_get_diff_accepts_supported_wiki(user_client):
    """T431887: allowlisted wiki (with trailing slash) is normalized and used."""
    diff_payload = {
        "title": "Test",
        "from_revid": 99,
        "to_revid": 100,
        "diff_html": "<table class=\"diff\"></table>",
        "diff_size": 1,
        "wiki_url": "https://en.wikipedia.org",
    }
    with patch("app.api.feed.MediaWikiClient") as mock_client:
        instance = mock_client.return_value
        instance.get_diff_for_revid = AsyncMock(return_value=diff_payload)

        response = await user_client.get(
            "/api/feed/diff",
            params={
                "revid": 100,
                "wiki_url": "https://en.wikipedia.org/",
            },
        )

    assert response.status_code == 200
    assert response.json()["to_revid"] == 100
    mock_client.assert_called_once_with("https://en.wikipedia.org")
    instance.get_diff_for_revid.assert_awaited_once_with(100, parent_revid=None)


@pytest.mark.asyncio
async def test_get_diff_default_wiki_when_omitted(user_client):
    """T431887: omitted wiki_url uses DEFAULT_WIKI_URL (always allowlisted)."""
    from app.config import get_settings
    from app.services.wikis import normalize_wiki_url

    expected = normalize_wiki_url(get_settings().default_wiki_url)
    diff_payload = {
        "title": "Test",
        "from_revid": 1,
        "to_revid": 2,
        "diff_html": "",
        "diff_size": 0,
        "wiki_url": expected,
    }
    with patch("app.api.feed.MediaWikiClient") as mock_client:
        instance = mock_client.return_value
        instance.get_diff_for_revid = AsyncMock(return_value=diff_payload)

        response = await user_client.get("/api/feed/diff", params={"revid": 2})

    assert response.status_code == 200
    mock_client.assert_called_once_with(expected)