import enum
import uuid

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.security import utcnow
from app.database import Base


class NoteTargetType(str, enum.Enum):
    article = "article"
    user = "user"


class NoteStatus(str, enum.Enum):
    published = "published"
    flagged = "flagged"
    removed = "removed"


class Note(Base):
    __tablename__ = "notes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    author_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    target_type: Mapped[NoteTargetType] = mapped_column(Enum(NoteTargetType))
    target_wiki_url: Mapped[str] = mapped_column(String(512))
    target_id: Mapped[str] = mapped_column(String(64), index=True)
    content: Mapped[str] = mapped_column(Text)
    status: Mapped[NoteStatus] = mapped_column(Enum(NoteStatus), default=NoteStatus.published)
    parent_note_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("notes.id"), nullable=True)
    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    author: Mapped["User"] = relationship(back_populates="notes")


from app.models.user import User  # noqa: E402