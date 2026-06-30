import uuid

import pytest
from sqlalchemy import select

from app.core.security import utcnow
from app.models.note import Note, NoteStatus, NoteTargetType
from app.models.user import User, UserRole, UserStatus


@pytest.mark.asyncio
async def test_create_threaded_note(user_client, db_session, active_user):
    parent = Note(
        id=str(uuid.uuid4()),
        author_id=active_user.id,
        target_type=NoteTargetType.article,
        target_wiki_url="https://fa.wikipedia.org",
        target_id="42",
        content="Parent note",
        status=NoteStatus.published,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    db_session.add(parent)
    await db_session.commit()

    response = await user_client.post(
        "/api/notes",
        json={
            "target_type": "article",
            "target_wiki_url": "https://fa.wikipedia.org",
            "target_id": "42",
            "content": "Reply note",
            "pii_attestation": True,
            "parent_note_id": parent.id,
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["parent_note_id"] == parent.id
    assert data["content"] == "Reply note"


@pytest.mark.asyncio
async def test_flag_note_moves_to_flagged_queue(db_session, active_user, admin_and_user_clients):
    client, user_client = admin_and_user_clients
    note = Note(
        id=str(uuid.uuid4()),
        author_id=active_user.id,
        target_type=NoteTargetType.user,
        target_wiki_url="https://fa.wikipedia.org",
        target_id="99",
        content="Flag me",
        status=NoteStatus.published,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    db_session.add(note)
    await db_session.commit()

    response = await user_client.post(f"/api/notes/{note.id}/flag")
    assert response.status_code == 200
    assert response.json()["status"] == "flagged"

    flagged = await client.get("/api/admin/flagged-notes")
    assert flagged.status_code == 200
    ids = [n["id"] for n in flagged.json()]
    assert note.id in ids


@pytest.mark.asyncio
async def test_admin_restore_note(client, db_session, active_user):
    note = Note(
        id=str(uuid.uuid4()),
        author_id=active_user.id,
        target_type=NoteTargetType.article,
        target_wiki_url="https://fa.wikipedia.org",
        target_id="7",
        content="Flagged content",
        status=NoteStatus.flagged,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    db_session.add(note)
    await db_session.commit()

    response = await client.post(f"/api/admin/notes/{note.id}/restore")
    assert response.status_code == 200
    assert response.json()["status"] == "published"

    result = await db_session.execute(select(Note).where(Note.id == note.id))
    assert result.scalar_one().status == NoteStatus.published


@pytest.mark.asyncio
async def test_reply_target_mismatch_rejected(user_client, db_session, active_user):
    parent = Note(
        id=str(uuid.uuid4()),
        author_id=active_user.id,
        target_type=NoteTargetType.article,
        target_wiki_url="https://fa.wikipedia.org",
        target_id="42",
        content="Parent",
        status=NoteStatus.published,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    db_session.add(parent)
    await db_session.commit()

    response = await user_client.post(
        "/api/notes",
        json={
            "target_type": "user",
            "target_wiki_url": "https://fa.wikipedia.org",
            "target_id": "42",
            "content": "Wrong target",
            "pii_attestation": True,
            "parent_note_id": parent.id,
        },
    )
    assert response.status_code == 400