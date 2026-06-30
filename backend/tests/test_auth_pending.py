import uuid
from datetime import timedelta

import pytest

from app.core.security import utcnow
from app.models.user import User, UserRole, UserStatus


@pytest.mark.asyncio
async def test_pending_status_queue_position(pending_client, db_session, pending_user):
    earlier = User(
        id=str(uuid.uuid4()),
        wikimedia_id=2001,
        username="EarlierPending",
        role=UserRole.user,
        status=UserStatus.pending_approval,
        created_at=utcnow() - timedelta(hours=1),
    )
    db_session.add(earlier)
    await db_session.commit()

    response = await pending_client.get("/api/auth/pending-status")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "pending_approval"
    assert data["pending_count"] == 2
    assert data["queue_position"] == 2


@pytest.mark.asyncio
async def test_pending_status_for_active_user(user_client):
    response = await user_client.get("/api/auth/pending-status")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "active"
    assert data["pending_count"] == 0
    assert data["queue_position"] is None


@pytest.mark.asyncio
async def test_me_includes_locale(pending_client):
    response = await pending_client.get("/api/auth/me")
    assert response.status_code == 200
    assert response.json()["locale"] == "en"