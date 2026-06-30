import json

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditAction, AuditLog
from app.models.user import User


async def log_audit(
    db: AsyncSession,
    admin: User,
    action: AuditAction,
    *,
    target_type: str,
    target_id: str,
    details: dict | None = None,
) -> AuditLog:
    entry = AuditLog(
        admin_id=admin.id,
        action=action,
        target_type=target_type,
        target_id=target_id,
        details=json.dumps(details or {}),
    )
    db.add(entry)
    return entry