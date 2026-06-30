import uuid

import pytest
from sqlalchemy import select

from app.core.security import utcnow
from app.models.audit_log import AuditAction, AuditLog
from app.models.user import User, UserRole, UserStatus
from app.services.audit import log_audit


@pytest.mark.asyncio
async def test_log_audit_persists_entry(db_session):
    admin = User(
        id=str(uuid.uuid4()),
        wikimedia_id=2001,
        username="Auditor",
        role=UserRole.admin,
        status=UserStatus.active,
        created_at=utcnow(),
    )
    db_session.add(admin)
    await db_session.flush()

    entry = await log_audit(
        db_session,
        admin,
        AuditAction.user_suspended,
        target_type="user",
        target_id="target-123",
        details={"reason": "abuse"},
    )
    await db_session.commit()

    result = await db_session.execute(select(AuditLog).where(AuditLog.id == entry.id))
    stored = result.scalar_one()
    assert stored.action == AuditAction.user_suspended
    assert stored.target_id == "target-123"
    assert stored.admin_id == admin.id