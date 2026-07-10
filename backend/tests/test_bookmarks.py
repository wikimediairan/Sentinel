import pytest
from unittest.mock import AsyncMock, patch

from app.models.bookmark import BookmarkType
from app.services.mediawiki import ResolvedTarget

USER_RESOLVED = ResolvedTarget(
    target_id="123",
    title="SuspiciousUser",
    target_url="https://fa.wikipedia.org/wiki/User:SuspiciousUser",
)
ARTICLE_RESOLVED = ResolvedTarget(
    target_id="456",
    title="Test Article",
    target_url="https://fa.wikipedia.org/wiki/Test_Article",
)


@pytest.mark.asyncio
async def test_create_user_bookmark(user_client):
    with patch("app.api.bookmarks.MediaWikiClient") as mock_client:
        instance = mock_client.return_value
        instance.resolve_user = AsyncMock(return_value=USER_RESOLVED)

        response = await user_client.post(
            "/api/bookmarks",
            json={"bookmark_type": "user", "query": "SuspiciousUser", "tags": ["watch"]},
        )

    assert response.status_code == 201
    data = response.json()
    assert data["bookmark_type"] == "user"
    assert data["title"] == "SuspiciousUser"
    assert data["tags"] == ["watch"]


@pytest.mark.asyncio
async def test_list_filter_by_tag_and_search(user_client):
    with patch("app.api.bookmarks.MediaWikiClient") as mock_client:
        instance = mock_client.return_value
        instance.resolve_user = AsyncMock(return_value=USER_RESOLVED)
        instance.resolve_article = AsyncMock(return_value=ARTICLE_RESOLVED)

        await user_client.post(
            "/api/bookmarks",
            json={"bookmark_type": "user", "query": "SuspiciousUser", "tags": ["vandal"]},
        )
        await user_client.post(
            "/api/bookmarks",
            json={"bookmark_type": "article", "query": "Test Article", "tags": ["review"]},
        )

    by_tag = await user_client.get("/api/bookmarks?tag=vandal")
    assert by_tag.status_code == 200
    assert len(by_tag.json()) == 1
    assert by_tag.json()[0]["bookmark_type"] == "user"

    by_search = await user_client.get("/api/bookmarks?q=Article")
    assert by_search.status_code == 200
    assert len(by_search.json()) == 1
    assert by_search.json()[0]["bookmark_type"] == "article"


@pytest.mark.asyncio
async def test_patch_and_delete_bookmark(user_client):
    with patch("app.api.bookmarks.MediaWikiClient") as mock_client:
        instance = mock_client.return_value
        instance.resolve_user = AsyncMock(return_value=USER_RESOLVED)

        created = await user_client.post(
            "/api/bookmarks",
            json={"bookmark_type": "user", "query": "SuspiciousUser"},
        )
    bookmark_id = created.json()["id"]

    patched = await user_client.patch(
        f"/api/bookmarks/{bookmark_id}",
        json={"tags": ["updated", "flagged"]},
    )
    assert patched.status_code == 200
    assert patched.json()["tags"] == ["updated", "flagged"]

    deleted = await user_client.delete(f"/api/bookmarks/{bookmark_id}")
    assert deleted.status_code == 204

    listed = await user_client.get("/api/bookmarks")
    assert bookmark_id not in [b["id"] for b in listed.json()]


@pytest.mark.asyncio
async def test_create_edit_bookmark(user_client):
    resolved = ResolvedTarget(
        target_id="12345",
        title="Test Article (rev 12345)",
        target_url="https://fa.wikipedia.org/w/index.php?diff=12345&oldid=prev",
    )
    with patch("app.api.bookmarks.MediaWikiClient") as mock_client:
        instance = mock_client.return_value
        instance.resolve_revision = AsyncMock(return_value=resolved)

        response = await user_client.post(
            "/api/bookmarks",
            json={
                "bookmark_type": "edit",
                "query": "12345",
                "tags": ["suspect"],
            },
        )

    assert response.status_code == 201
    data = response.json()
    assert data["bookmark_type"] == BookmarkType.edit.value
    assert data["target_id"] == "12345"
    assert data["tags"] == ["suspect"]


@pytest.mark.asyncio
async def test_create_bookmark_rejects_unsupported_wiki(user_client):
    """T431886: non-allowlisted wiki_url must 400 before MediaWiki is called."""
    with patch("app.api.bookmarks.MediaWikiClient") as mock_client:
        response = await user_client.post(
            "/api/bookmarks",
            json={
                "bookmark_type": "user",
                "query": "Someone",
                "wiki_url": "https://not-a-real-wiki.example.org",
            },
        )

    assert response.status_code == 400
    assert "supported" in response.json()["detail"].lower()
    mock_client.assert_not_called()


@pytest.mark.asyncio
async def test_create_bookmark_accepts_supported_wiki(user_client):
    """T431886: allowlisted wiki (with trailing slash) is normalized and used."""
    with patch("app.api.bookmarks.MediaWikiClient") as mock_client:
        instance = mock_client.return_value
        instance.resolve_user = AsyncMock(return_value=USER_RESOLVED)

        response = await user_client.post(
            "/api/bookmarks",
            json={
                "bookmark_type": "user",
                "query": "SuspiciousUser",
                "wiki_url": "https://en.wikipedia.org/",
            },
        )

    assert response.status_code == 201
    data = response.json()
    assert data["wiki_url"] == "https://en.wikipedia.org"
    mock_client.assert_called_once_with("https://en.wikipedia.org")


@pytest.mark.asyncio
async def test_create_bookmark_default_wiki_when_omitted(user_client):
    """T431886: omitted wiki_url uses DEFAULT_WIKI_URL (always allowlisted)."""
    with patch("app.api.bookmarks.MediaWikiClient") as mock_client:
        instance = mock_client.return_value
        instance.resolve_user = AsyncMock(return_value=USER_RESOLVED)

        response = await user_client.post(
            "/api/bookmarks",
            json={"bookmark_type": "user", "query": "SuspiciousUser"},
        )

    assert response.status_code == 201
    from app.config import get_settings
    from app.services.wikis import normalize_wiki_url

    expected = normalize_wiki_url(get_settings().default_wiki_url)
    assert response.json()["wiki_url"] == expected
    mock_client.assert_called_once_with(expected)
