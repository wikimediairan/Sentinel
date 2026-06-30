from datetime import datetime

from pydantic import BaseModel, Field

from app.models.note import NoteStatus, NoteTargetType


class NoteCreate(BaseModel):
    target_type: NoteTargetType
    target_wiki_url: str
    target_id: str
    content: str = Field(min_length=1, max_length=10000)
    pii_attestation: bool = Field(description="User confirms note contains no PII")
    parent_note_id: str | None = None


class NoteResponse(BaseModel):
    id: str
    author_id: str
    author_username: str
    target_type: NoteTargetType
    target_wiki_url: str
    target_id: str
    content: str
    status: NoteStatus
    parent_note_id: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}