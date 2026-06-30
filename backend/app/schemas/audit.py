from datetime import datetime

from pydantic import BaseModel

from app.models.audit_log import AuditAction


class AuditLogResponse(BaseModel):
    id: str
    admin_id: str
    admin_username: str
    action: AuditAction
    target_type: str
    target_id: str
    details: dict
    created_at: datetime

    model_config = {"from_attributes": True}