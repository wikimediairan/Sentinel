#!/usr/bin/env python3
"""Smoke-test Wikimedia EventStreams connectivity and Sentinel listener.

Usage (from backend/):
    python scripts/test_eventstreams.py              # raw stream sample
    python scripts/test_eventstreams.py --listener   # full listener for 30s
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time

import httpx

from app.config import get_settings
from app.services.eventstream_listener import _parse_stream_line


async def test_raw_stream(seconds: float = 15.0) -> int:
    settings = get_settings()
    url = settings.eventstreams_url
    headers = {"User-Agent": settings.user_agent, "Accept": "application/json"}
    print(f"Connecting to {url} for {seconds:.0f}s…")

    count = 0
    fa_count = 0
    deadline = time.monotonic() + seconds

    async with httpx.AsyncClient(timeout=None, headers=headers) as client:
        async with client.stream("GET", url) as response:
            response.raise_for_status()
            print(f"HTTP {response.status_code} — streaming recentchange events\n")
            async for line in response.aiter_lines():
                if time.monotonic() >= deadline:
                    break
                event = _parse_stream_line(line)
                if event is None:
                    continue
                count += 1
                domain = (event.get("meta") or {}).get("domain", "?")
                user = event.get("user", "?")
                title = event.get("title", "?")
                rev = (event.get("revision") or {}).get("new", "?")
                if domain == "fa.wikipedia.org":
                    fa_count += 1
                if count <= 5:
                    print(f"  [{count}] {domain} | {user} | {title} | rev {rev}")
                elif count == 6:
                    print("  …")

    print(f"\nReceived {count} events ({fa_count} on fa.wikipedia.org)")
    return count


async def test_listener(seconds: float = 30.0) -> None:
    from app.services.eventstream_listener import EventStreamListener

    listener = EventStreamListener()
    await listener.start()
    print(f"EventStreamListener running for {seconds:.0f}s (check logs for publish activity)…")
    try:
        await asyncio.sleep(seconds)
    finally:
        await listener.stop()
    print("Listener stopped cleanly.")


def main() -> int:
    parser = argparse.ArgumentParser(description="EventStreams smoke test")
    parser.add_argument("--listener", action="store_true", help="Run full Sentinel listener")
    parser.add_argument("--seconds", type=float, default=None, help="How long to listen")
    args = parser.parse_args()

    if args.listener:
        secs = args.seconds or 30.0
        asyncio.run(test_listener(secs))
        return 0

    secs = args.seconds or 15.0
    count = asyncio.run(test_raw_stream(secs))
    if count == 0:
        print("FAIL: no events received", file=sys.stderr)
        return 1
    print("OK: EventStreams reachable")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())