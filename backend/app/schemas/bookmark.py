from datetime import datetime

from pydantic import BaseModel, Field

from app.models.bookmark import BookmarkType


class BookmarkCreate(BaseModel):
    bookmark_type: BookmarkType
    wiki_url: str | None = None
    query: str = Field(min_length=1, max_length=512, description="Username, article title, or numeric ID")
    tags: list[str] = Field(default_factory=list)
    collection_ids: list[str] = Field(default_factory=list)


class BookmarkUpdate(BaseModel):
    tags: list[str] | None = None
    collection_ids: list[str] | None = None


class BookmarkResponse(BaseModel):
    id: str
    bookmark_type: BookmarkType
    wiki_url: str
    target_id: str
    target_url: str
    title: str
    tags: list[str]
    collection_ids: list[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}