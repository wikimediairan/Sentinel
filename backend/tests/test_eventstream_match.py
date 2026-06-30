import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.eventstream_listener import EventStreamListener


@pytest.mark.asyncio
async def test_handle_event_notifies_bookmarked_user():
    listener = EventStreamListener()
    listener._user_watches = {("fa.wikipedia.org", "arian"): {"user-1"}}
    listener._article_watches = {}
    listener._article_title_watches = {}

    redis = AsyncMock()
    redis.get = AsyncMock(return_value=None)
    redis.set = AsyncMock()
    redis.publish = AsyncMock()

    event = {
        "type": "edit",
        "meta": {"domain": "fa.wikipedia.org", "dt": "2026-06-30T12:00:00Z"},
        "user": "Arian",
        "title": "Test article",
        "revision": {"old": 1, "new": 2},
        "comment": "test",
        "length": {"old": 100, "new": 110},
    }

    with patch("app.services.eventstream_listener.get_redis", return_value=redis):
        await listener._handle_event(event)

    redis.publish.assert_called_once()
    payload = json.loads(redis.publish.call_args[0][1])
    assert payload["revid"] == 2
    assert payload["username"] == "Arian"
    assert payload["source"] == "user"