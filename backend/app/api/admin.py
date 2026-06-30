import json

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import utcnow
from app.database import get_db
from app.dependencies import require_admin
from app.models.audit_log import AuditAction
from app.models.note import Note, NoteStatus
from app.models.user import User, UserRole, UserStatus
from app.schemas.audit import AuditLogResponse
from app.schemas.note import NoteResponse
from app.schemas.user import UserPublic
from app.services.audit import log_audit

router = APIRouter()


class RejectUserRequest(BaseModel):
    reason: str = ""


class SuspendUserRequest(BaseModel):
    reason: str = ""


@router.get("/pending-users", response_model=list[UserPublic])
async def pending_users(
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> list[User]:
    result = await db.execute(
        select(User)
        .where(User.status == UserStatus.pending_approval)
        .order_by(User.created_at.asc())
    )
    return list(result.scalars().all())


@router.get("/users", response_model=list[UserPublic])
async def list_users(
    status: UserStatus | None = Query(default=None),
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> list[User]:
    stmt = select(User).where(User.role != UserRole.admin).order_by(User.username.asc())
    if status:
        stmt = stmt.where(User.status == status)
    else:
        stmt = stmt.where(User.status.in_([UserStatus.active, UserStatus.suspended]))
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.post("/users/{user_id}/approve", response_model=UserPublic)
async def approve_user(
    user_id: str,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> User:
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.status = UserStatus.active
    user.approved_by = admin.id
    user.approved_at = utcnow()
    await log_audit(
        db,
        admin,
        AuditAction.user_approved,
        target_type="user",
        target_id=user.id,
        details={"username": user.username},
    )
    await db.commit()
    await db.refresh(user)
    return user


@router.post("/users/{user_id}/reject", response_model=UserPublic)
async def reject_user(
    user_id: str,
    payload: RejectUserRequest,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> User:
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.status = UserStatus.rejected
    user.approved_by = admin.id
    user.approved_at = utcnow()
    await log_audit(
        db,
        admin,
        AuditAction.user_rejected,
        target_type="user",
        target_id=user.id,
        details={"username": user.username, "reason": payload.reason},
    )
    await db.commit()
    await db.refresh(user)
    return user


@router.post("/users/{user_id}/suspend", response_model=UserPublic)
async def suspend_user(
    user_id: str,
    payload: SuspendUserRequest,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> User:
    if user_id == admin.id:
        raise HTTPException(status_code=400, detail="Cannot suspend yourself")
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.role == UserRole.admin:
        raise HTTPException(status_code=400, detail="Cannot suspend an admin")
    if user.status != UserStatus.active:
        raise HTTPException(status_code=400, detail="Only active users can be suspended")
    user.status = UserStatus.suspended
    await log_audit(
        db,
        admin,
        AuditAction.user_suspended,
        target_type="user",
        target_id=user.id,
        details={"username": user.username, "reason": payload.reason},
    )
    await db.commit()
    await db.refresh(user)
    return user


@router.post("/users/{user_id}/reinstate", response_model=UserPublic)
async def reinstate_user(
    user_id: str,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> User:
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.status != UserStatus.suspended:
        raise HTTPException(status_code=400, detail="Only suspended users can be reinstated")
    user.status = UserStatus.active
    await log_audit(
        db,
        admin,
        AuditAction.user_reinstated,
        target_type="user",
        target_id=user.id,
        details={"username": user.username},
    )
    await db.commit()
    await db.refresh(user)
    return user


@router.get("/flagged-notes", response_model=list[NoteResponse])
async def flagged_notes(
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> list[NoteResponse]:
    result = await db.execute(
        select(Note, User.username)
        .join(User, User.id == Note.author_id)
        .where(Note.status == NoteStatus.flagged)
        .order_by(Note.updated_at.desc())
    )
    rows = result.all()
    return [
        NoteResponse(
            id=note.id,
            author_id=note.author_id,
            author_username=username,
            target_type=note.target_type,
            target_wiki_url=note.target_wiki_url,
            target_id=note.target_id,
            content=note.content,
            status=note.status,
            parent_note_id=note.parent_note_id,
            created_at=note.created_at,
            updated_at=note.updated_at,
        )
        for note, username in rows
    ]


@router.post("/notes/{note_id}/restore", response_model=NoteResponse)
async def restore_note(
    note_id: str,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> NoteResponse:
    result = await db.execute(
        select(Note, User.username).join(User, User.id == Note.author_id).where(Note.id == note_id)
    )
    row = result.one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Note not found")
    note, username = row
    if note.status != NoteStatus.flagged:
        raise HTTPException(status_code=400, detail="Only flagged notes can be restored")
    note.status = NoteStatus.published
    note.updated_at = utcnow()
    await log_audit(
        db,
        admin,
        AuditAction.note_restored,
        target_type="note",
        target_id=note.id,
        details={"author_username": username},
    )
    await db.commit()
    await db.refresh(note)
    return NoteResponse(
        id=note.id,
        author_id=note.author_id,
        author_username=username,
        target_type=note.target_type,
        target_wiki_url=note.target_wiki_url,
        target_id=note.target_id,
        content=note.content,
        status=note.status,
        parent_note_id=note.parent_note_id,
        created_at=note.created_at,
        updated_at=note.updated_at,
    )


@router.post("/notes/{note_id}/remove", response_model=NoteResponse)
async def remove_note(
    note_id: str,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> NoteResponse:
    result = await db.execute(
        select(Note, User.username).join(User, User.id == Note.author_id).where(Note.id == note_id)
    )
    row = result.one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Note not found")
    note, username = row
    if note.status not in (NoteStatus.flagged, NoteStatus.published):
        raise HTTPException(status_code=400, detail="Note already removed")
    note.status = NoteStatus.removed
    note.updated_at = utcnow()
    await log_audit(
        db,
        admin,
        AuditAction.note_removed,
        target_type="note",
        target_id=note.id,
        details={"author_username": username},
    )
    await db.commit()
    await db.refresh(note)
    return NoteResponse(
        id=note.id,
        author_id=note.author_id,
        author_username=username,
        target_type=note.target_type,
        target_wiki_url=note.target_wiki_url,
        target_id=note.target_id,
        content=note.content,
        status=note.status,
        parent_note_id=note.parent_note_id,
        created_at=note.created_at,
        updated_at=note.updated_at,
    )


@router.get("/audit-logs", response_model=list[AuditLogResponse])
async def audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> list[AuditLogResponse]:
    from app.models.audit_log import AuditLog

    result = await db.execute(
        select(AuditLog, User.username)
        .join(User, User.id == AuditLog.admin_id)
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
    )
    rows = result.all()
    return [
        AuditLogResponse(
            id=log.id,
            admin_id=log.admin_id,
            admin_username=username,
            action=log.action,
            target_type=log.target_type,
            target_id=log.target_id,
            details=json.loads(log.details or "{}"),
            created_at=log.created_at,
        )
        for log, username in rows
    ]