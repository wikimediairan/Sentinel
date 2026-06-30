from fastapi import APIRouter

from app.api import admin, auth, bookmarks, collections, feed, notes, settings

api_router = APIRouter(prefix="/api")
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(settings.router, prefix="/settings", tags=["settings"])
api_router.include_router(bookmarks.router, prefix="/bookmarks", tags=["bookmarks"])
api_router.include_router(collections.router, prefix="/collections", tags=["collections"])
api_router.include_router(notes.router, prefix="/notes", tags=["notes"])
api_router.include_router(feed.router, prefix="/feed", tags=["feed"])
api_router.include_router(admin.router, prefix="/admin", tags=["admin"])