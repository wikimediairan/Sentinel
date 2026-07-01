import re

from pydantic import BaseModel, Field, field_validator


class UserSettingsResponse(BaseModel):
    wiki_url: str
    locale: str
    supported_wikis: list[dict[str, str]]


class UserSettingsUpdate(BaseModel):
    wiki_url: str | None = Field(default=None, min_length=1, max_length=512)
    locale: str | None = Field(default=None, max_length=16)

    @field_validator("locale")
    @classmethod
    def validate_locale(cls, value: str | None) -> str | None:
        if value is None:
            return value
        if not re.fullmatch(r"[a-z]{2,3}(?:-[A-Za-z0-9]+)?", value):
            raise ValueError("Invalid locale code")
        return value