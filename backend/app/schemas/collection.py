from datetime import datetime

from pydantic import BaseModel, Field


class CollectionCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str = ""
    is_shared: bool = False


class CollectionUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=255)
    description: str | None = None
    is_shared: bool | None = None


class CollectionResponse(BaseModel):
    id: str
    name: str
    description: str
    is_shared: bool
    bookmark_count: int = 0
    is_owner: bool = True
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}