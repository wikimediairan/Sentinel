import enum
import uuid

import json

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.security import utcnow
from app.database import Base


class BookmarkType(str, enum.Enum):
    article = "article"
    user = "user"
    edit = "edit"


class Bookmark(Base):
    __tablename__ = "bookmarks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    bookmark_type: Mapped[BookmarkType] = mapped_column(Enum(BookmarkType))
    wiki_url: Mapped[str] = mapped_column(String(512))
    target_id: Mapped[str] = mapped_column(String(64), index=True)
    target_url: Mapped[str] = mapped_column(String(1024))
    title: Mapped[str] = mapped_column(String(512))
    tags: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    owner: Mapped["User"] = relationship(back_populates="bookmarks")
    collections: Mapped[list["Collection"]] = relationship(
        secondary="collection_bookmarks",
        back_populates="bookmarks",
    )

    @property
    def tag_list(self) -> list[str]:
        try:
            data = json.loads(self.tags or "[]")
            return [str(t) for t in data] if isinstance(data, list) else []
        except json.JSONDecodeError:
            return []

    def set_tag_list(self, tags: list[str]) -> None:
        self.tags = json.dumps(tags)


from app.models.collection import Collection  # noqa: E402
from app.models.user import User  # noqa: E402