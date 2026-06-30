from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class CollectionBookmark(Base):
    __tablename__ = "collection_bookmarks"

    collection_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("collections.id", ondelete="CASCADE"), primary_key=True
    )
    bookmark_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("bookmarks.id", ondelete="CASCADE"), primary_key=True
    )