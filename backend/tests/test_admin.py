import uuid

import pytest
from sqlalchemy import select

from app.core.security import utcnow
from app.models.audit_log import AuditAction, AuditLog
from app.models.user import User, UserRole, UserStatus


@pytest.mark.asyncio
async def test_suspend_and_reinstate_user(client, db_session, admin_user):
    target = User(
        id=str(uuid.uuid4()),
        wikimedia_id=3001,
        username="ToSuspend",
        role=UserRole.user,
        status=UserStatus.active,
        created_at=utcnow(),
    )
    db_session.add(target)
    await db_session.commit()

    response = await client.post(
        f"/api/admin/users/{target.id}/suspend",
        json={"reason": "test suspension"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "suspended"

    audit = await db_session.execute(
        select(AuditLog).where(
            AuditLog.action == AuditAction.user_suspended,
            AuditLog.target_id == target.id,
        )
    )
    assert audit.scalar_one_or_none() is not None

    response = await client.post(f"/api/admin/users/{target.id}/reinstate")
    assert response.status_code == 200
    assert response.json()["status"] == "active"


@pytest.mark.asyncio
async def test_cannot_suspend_admin(client, db_session, admin_user):
    other_admin = User(
        id=str(uuid.uuid4()),
        wikimedia_id=3002,
        username="OtherAdmin",
        role=UserRole.admin,
        status=UserStatus.active,
        created_at=utcnow(),
    )
    db_session.add(other_admin)
    await db_session.commit()

    response = await client.post(
        f"/api/admin/users/{other_admin.id}/suspend",
        json={"reason": "nope"},
    )
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_approve_pending_user(client, db_session, admin_user):
    pending = User(
        id=str(uuid.uuid4()),
        wikimedia_id=3003,
        username="AwaitingApproval",
        role=UserRole.user,
        status=UserStatus.pending_approval,
        created_at=utcnow(),
    )
    db_session.add(pending)
    await db_session.commit()

    response = await client.post(f"/api/admin/users/{pending.id}/approve")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "active"
    assert data["username"] == "AwaitingApproval"


@pytest.mark.asyncio
async def test_reject_pending_user(client, db_session, admin_user):
    pending = User(
        id=str(uuid.uuid4()),
        wikimedia_id=3004,
        username="ToReject",
        role=UserRole.user,
        status=UserStatus.pending_approval,
        created_at=utcnow(),
    )
    db_session.add(pending)
    await db_session.commit()

    response = await client.post(
        f"/api/admin/users/{pending.id}/reject",
        json={"reason": "not a patroller"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "rejected"


@pytest.mark.asyncio
async def test_audit_logs_endpoint(client, db_session, admin_user):
    response = await client.get("/api/admin/audit-logs")
    assert response.status_code == 200
    assert isinstance(response.json(), list)