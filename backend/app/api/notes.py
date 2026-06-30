from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import utcnow
from app.database import get_db
from app.dependencies import require_active_user
from app.models.note import Note, NoteStatus
from app.models.user import User, UserRole
from app.schemas.note import NoteCreate, NoteResponse

router = APIRouter()


def _note_response(note: Note, author_username: str) -> NoteResponse:
    return NoteResponse(
        id=note.id,
        author_id=note.author_id,
        author_username=author_username,
        target_type=note.target_type,
        target_wiki_url=note.target_wiki_url,
        target_id=note.target_id,
        content=note.content,
        status=note.status,
        parent_note_id=note.parent_note_id,
        created_at=note.created_at,
        updated_at=note.updated_at,
    )


@router.post("", response_model=NoteResponse, status_code=status.HTTP_201_CREATED)
async def create_note(
    payload: NoteCreate,
    user: User = Depends(require_active_user),
    db: AsyncSession = Depends(get_db),
) -> NoteResponse:
    if not payload.pii_attestation:
        raise HTTPException(status_code=400, detail="PII attestation required")

    parent_note_id = payload.parent_note_id
    if parent_note_id:
        parent_result = await db.execute(select(Note).where(Note.id == parent_note_id))
        parent = parent_result.scalar_one_or_none()
        if not parent:
            raise HTTPException(status_code=404, detail="Parent note not found")
        if parent.status != NoteStatus.published:
            raise HTTPException(status_code=400, detail="Cannot reply to a non-published note")
        if (
            parent.target_type != payload.target_type
            or parent.target_wiki_url != payload.target_wiki_url
            or parent.target_id != payload.target_id
        ):
            raise HTTPException(status_code=400, detail="Reply target must match parent note target")

    note = Note(
        author_id=user.id,
        target_type=payload.target_type,
        target_wiki_url=payload.target_wiki_url,
        target_id=payload.target_id,
        content=payload.content,
        status=NoteStatus.published,
        parent_note_id=parent_note_id,
    )
    db.add(note)
    await db.commit()
    await db.refresh(note)
    return _note_response(note, user.username)


@router.get("", response_model=list[NoteResponse])
async def list_notes(
    target_type: str = Query(...),
    target_wiki_url: str = Query(...),
    target_id: str = Query(...),
    user: User = Depends(require_active_user),
    db: AsyncSession = Depends(get_db),
) -> list[NoteResponse]:
    result = await db.execute(
        select(Note, User.username)
        .join(User, User.id == Note.author_id)
        .where(
            Note.target_type == target_type,
            Note.target_wiki_url == target_wiki_url,
            Note.target_id == target_id,
            Note.status == NoteStatus.published,
        )
        .order_by(Note.created_at.asc())
    )
    rows = result.all()
    return [_note_response(note, username) for note, username in rows]


@router.post("/{note_id}/flag", response_model=NoteResponse)
async def flag_note(
    note_id: str,
    user: User = Depends(require_active_user),
    db: AsyncSession = Depends(get_db),
) -> NoteResponse:
    result = await db.execute(
        select(Note, User.username).join(User, User.id == Note.author_id).where(Note.id == note_id)
    )
    row = result.one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Note not found")
    note, author_username = row
    if note.status != NoteStatus.published:
        raise HTTPException(status_code=400, detail="Only published notes can be flagged")
    note.status = NoteStatus.flagged
    note.updated_at = utcnow()
    await db.commit()
    await db.refresh(note)
    return _note_response(note, author_username)


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_note(
    note_id: str,
    user: User = Depends(require_active_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    result = await db.execute(select(Note).where(Note.id == note_id))
    note = result.scalar_one_or_none()
    if not note:
        raise HTTPException(status_code=404, detail="Note not found")
    if note.author_id != user.id and user.role != UserRole.admin:
        raise HTTPException(status_code=403, detail="Not allowed")
    await db.delete(note)
    await db.commit()