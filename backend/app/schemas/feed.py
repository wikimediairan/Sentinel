from typing import Literal

from pydantic import BaseModel


class UserEditItem(BaseModel):
    revid: int
    username: str
    title: str
    timestamp: str
    comment: str
    sizechange: int | None = None
    wiki_url: str
    diff_url: str
    source: Literal["user", "article"] = "user"
    page_id: str | None = None
    parent_revid: int | None = None