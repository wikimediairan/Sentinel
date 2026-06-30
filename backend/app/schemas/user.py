from datetime import datetime

from pydantic import BaseModel

from app.models.user import UserRole, UserStatus


class UserPublic(BaseModel):
    id: str
    username: str
    wiki_url: str
    locale: str
    role: UserRole
    status: UserStatus
    created_at: datetime
    last_login: datetime | None

    model_config = {"from_attributes": True}


class PendingStatusResponse(BaseModel):
    status: UserStatus
    pending_count: int
    queue_position: int | None = None