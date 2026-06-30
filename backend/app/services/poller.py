"""Standalone feed poller for Toolforge continuous jobs.

Run from the backend directory:
    python -m app.services.poller

Disable the in-process poller on the webservice when using this job:
    FEED_POLLER_ENABLED=false
"""

from __future__ import annotations

import asyncio
import logging
import signal

from app.config import get_settings
from app.services.feed_poller import FeedPoller

logger = logging.getLogger(__name__)


async def _run() -> None:
    settings = get_settings()
    poller = FeedPoller(interval_seconds=settings.feed_poll_interval_seconds)
    stop = asyncio.Event()

    def _request_stop(*_args) -> None:
        logger.info("Shutdown requested")
        stop.set()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, _request_stop)
        except NotImplementedError:
            pass

    await poller.start()
    logger.info("Sentinel feed poller running (interval=%ss)", settings.feed_poll_interval_seconds)
    try:
        await stop.wait()
    finally:
        await poller.stop()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    asyncio.run(_run())


if __name__ == "__main__":
    main()