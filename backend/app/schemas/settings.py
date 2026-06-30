from typing import Literal

from pydantic import BaseModel, Field


class UserSettingsResponse(BaseModel):
    wiki_url: str
    locale: str
    supported_wikis: list[dict[str, str]]


class UserSettingsUpdate(BaseModel):
    wiki_url: str | None = Field(default=None, min_length=1, max_length=512)
    locale: Literal["en", "fa"] | None = None