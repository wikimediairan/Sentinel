import pytest


@pytest.mark.asyncio
async def test_get_settings(user_client, active_user):
    response = await user_client.get("/api/settings")
    assert response.status_code == 200
    data = response.json()
    assert data["wiki_url"] == active_user.wiki_url.rstrip("/")
    assert data["locale"] == "en"
    assert len(data["supported_wikis"]) >= 1


@pytest.mark.asyncio
async def test_update_settings(user_client, active_user):
    wikis = (await user_client.get("/api/settings")).json()["supported_wikis"]
    new_wiki = wikis[-1]["url"]

    response = await user_client.patch("/api/settings", json={"wiki_url": new_wiki})
    assert response.status_code == 200
    assert response.json()["wiki_url"] == new_wiki


@pytest.mark.asyncio
async def test_update_locale_only(user_client):
    response = await user_client.patch("/api/settings", json={"locale": "fa"})
    assert response.status_code == 200
    assert response.json()["locale"] == "fa"


@pytest.mark.asyncio
async def test_update_translatewiki_locale_code(user_client):
    response = await user_client.patch("/api/settings", json={"locale": "be-tarask"})
    assert response.status_code == 200
    assert response.json()["locale"] == "be-tarask"


@pytest.mark.asyncio
async def test_reject_locale_too_long(user_client):
    response = await user_client.patch("/api/settings", json={"locale": "en-LatinAmericaExtra"})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_reject_empty_settings_update(user_client):
    response = await user_client.patch("/api/settings", json={})
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_reject_unsupported_wiki(user_client):
    response = await user_client.patch(
        "/api/settings",
        json={"wiki_url": "https://not-a-real-wiki.example.org"},
    )
    assert response.status_code == 400