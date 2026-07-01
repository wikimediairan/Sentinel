from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

import logging

import app.models  # noqa: F401 — register ORM mappers before background tasks

from app.api import api_router
from app.config import get_settings
from app.services.eventstream_listener import EventStreamListener
from app.services.feed_poller import FeedPoller

STATIC_DIR = Path(__file__).parent / "static"
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    poller: FeedPoller | None = None
    eventstreams: EventStreamListener | None = None
    if settings.feed_poller_enabled:
        poller = FeedPoller(interval_seconds=settings.feed_poll_interval_seconds)
        await poller.start()
        app.state.feed_poller = poller
    if settings.eventstreams_enabled:
        eventstreams = EventStreamListener()
        await eventstreams.start()
        app.state.eventstream_listener = eventstreams
        logger.info("EventStreams listener enabled")
    yield
    if eventstreams:
        await eventstreams.stop()
    if poller:
        await poller.stop()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Sentinel", version="0.2.0", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router)

    @app.get("/health")
    async def health() -> dict:
        index = STATIC_DIR / "index.html"
        return {
            "status": "ok",
            "service": "sentinel",
            "frontend": "built" if index.exists() else "missing",
            "static_dir": str(STATIC_DIR),
        }

    index_path = STATIC_DIR / "index.html"
    if index_path.exists():
        assets_dir = STATIC_DIR / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

        @app.get("/{full_path:path}")
        async def spa_fallback(full_path: str) -> FileResponse:
            if full_path.startswith("api/"):
                from fastapi import HTTPException

                raise HTTPException(status_code=404)
            index = STATIC_DIR / "index.html"
            if index.exists():
                return FileResponse(index)
            from fastapi import HTTPException

            raise HTTPException(status_code=404, detail="Frontend not built")
    else:
        logger.warning("Frontend static files missing at %s", STATIC_DIR)

    return app


app = create_app()