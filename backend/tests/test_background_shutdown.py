import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.services.eventstream_listener import EventStreamListener
from app.services.feed_poller import FeedPoller


@pytest.mark.asyncio
async def test_eventstream_stop_unblocks_during_reconnect_wait():
    listener = EventStreamListener()
    started = asyncio.Event()

    async def fake_loop() -> None:
        started.set()
        await listener._stop.wait()

    listener._task = asyncio.create_task(fake_loop())
    await started.wait()

    await asyncio.wait_for(listener.stop(), timeout=1.0)
    assert listener._task is None


@pytest.mark.asyncio
async def test_eventstream_stop_closes_active_stream():
    listener = EventStreamListener()
    response = MagicMock()
    response.aclose = AsyncMock()
    listener._stream_response = response
    listener._task = asyncio.create_task(asyncio.sleep(3600))

    await asyncio.wait_for(listener.stop(), timeout=1.0)

    response.aclose.assert_awaited_once()
    assert listener._stream_response is None


@pytest.mark.asyncio
async def test_feed_poller_stop_cancels_sleeping_task():
    poller = FeedPoller(interval_seconds=60)
    started = asyncio.Event()

    async def fake_loop() -> None:
        started.set()
        await asyncio.sleep(3600)

    poller._task = asyncio.create_task(fake_loop())
    await started.wait()

    await asyncio.wait_for(poller.stop(), timeout=1.0)
    assert poller._task is None