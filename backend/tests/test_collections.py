import pytest
from unittest.mock import AsyncMock, patch

from app.services.mediawiki import ResolvedTarget


@pytest.mark.asyncio
async def test_create_and_list_collection(user_client):
    response = await user_client.post(
        "/api/collections",
        json={"name": "New users", "description": "Under watch", "is_shared": True},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "New users"
    assert data["is_shared"] is True
    assert data["is_owner"] is True
    assert data["bookmark_count"] == 0

    listed = await user_client.get("/api/collections")
    assert listed.status_code == 200
    names = [c["name"] for c in listed.json()]
    assert "New users" in names


@pytest.mark.asyncio
async def test_update_and_delete_collection(user_client):
    created = await user_client.post("/api/collections", json={"name": "Temp"})
    collection_id = created.json()["id"]

    updated = await user_client.put(
        f"/api/collections/{collection_id}",
        json={"name": "Renamed", "is_shared": False},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Renamed"
    assert updated.json()["is_shared"] is False

    deleted = await user_client.delete(f"/api/collections/{collection_id}")
    assert deleted.status_code == 204

    listed = await user_client.get("/api/collections")
    assert collection_id not in [c["id"] for c in listed.json()]


@pytest.mark.asyncio
async def test_add_bookmark_to_collection(user_client):
    resolved = ResolvedTarget(
        target_id="555",
        title="WatchUser",
        target_url="https://fa.wikipedia.org/wiki/User:WatchUser",
    )
    with patch("app.api.bookmarks.MediaWikiClient") as mock_client:
        instance = mock_client.return_value
        instance.resolve_user = AsyncMock(return_value=resolved)

        bookmark = await user_client.post(
            "/api/bookmarks",
            json={"bookmark_type": "user", "query": "WatchUser"},
        )
    bookmark_id = bookmark.json()["id"]

    collection = await user_client.post("/api/collections", json={"name": "Cases"})
    collection_id = collection.json()["id"]

    linked = await user_client.post(f"/api/collections/{collection_id}/bookmarks/{bookmark_id}")
    assert linked.status_code == 204

    listed = await user_client.get("/api/collections")
    match = next(c for c in listed.json() if c["id"] == collection_id)
    assert match["bookmark_count"] == 1