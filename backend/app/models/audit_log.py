import enum
import uuid

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.security import utcnow
from app.database import Base


class AuditAction(str, enum.Enum):
    user_approved = "user_approved"
    user_rejected = "user_rejected"
    user_suspended = "user_suspended"
    user_reinstated = "user_reinstated"
    note_flagged = "note_flagged"
    note_restored = "note_restored"
    note_removed = "note_removed"


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    admin_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    action: Mapped[AuditAction] = mapped_column(Enum(AuditAction))
    target_type: Mapped[str] = mapped_column(String(64))
    target_id: Mapped[str] = mapped_column(String(64), index=True)
    details: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), default=utcnow)

    admin: Mapped["User"] = relationship(back_populates="audit_logs")


from app.models.user import User  # noqa: E402