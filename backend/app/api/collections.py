from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.security import utcnow
from app.database import get_db
from app.dependencies import require_active_user
from app.models.bookmark import Bookmark
from app.models.collection import Collection
from app.models.collection_bookmark import CollectionBookmark
from app.models.user import User
from app.schemas.collection import CollectionCreate, CollectionResponse, CollectionUpdate

router = APIRouter()


def _to_response(collection: Collection, *, is_owner: bool, bookmark_count: int) -> CollectionResponse:
    return CollectionResponse(
        id=collection.id,
        name=collection.name,
        description=collection.description,
        is_shared=collection.is_shared,
        bookmark_count=bookmark_count,
        is_owner=is_owner,
        created_at=collection.created_at,
        updated_at=collection.updated_at,
    )


@router.post("", response_model=CollectionResponse, status_code=status.HTTP_201_CREATED)
async def create_collection(
    payload: CollectionCreate,
    user: User = Depends(require_active_user),
    db: AsyncSession = Depends(get_db),
) -> CollectionResponse:
    collection = Collection(
        user_id=user.id,
        name=payload.name,
        description=payload.description,
        is_shared=payload.is_shared,
    )
    db.add(collection)
    await db.commit()
    await db.refresh(collection)
    return _to_response(collection, is_owner=True, bookmark_count=0)


@router.get("", response_model=list[CollectionResponse])
async def list_collections(
    user: User = Depends(require_active_user),
    db: AsyncSession = Depends(get_db),
) -> list[CollectionResponse]:
    result = await db.execute(
        select(Collection)
        .where(or_(Collection.user_id == user.id, Collection.is_shared.is_(True)))
        .order_by(Collection.name.asc())
    )
    collections = list(result.scalars().all())
    responses: list[CollectionResponse] = []
    for collection in collections:
        count_result = await db.execute(
            select(func.count())
            .select_from(CollectionBookmark)
            .join(Bookmark, Bookmark.id == CollectionBookmark.bookmark_id)
            .where(
                CollectionBookmark.collection_id == collection.id,
                Bookmark.user_id == user.id,
            )
        )
        count = count_result.scalar_one()
        responses.append(
            _to_response(collection, is_owner=collection.user_id == user.id, bookmark_count=count)
        )
    return responses


@router.put("/{collection_id}", response_model=CollectionResponse)
async def update_collection(
    collection_id: str,
    payload: CollectionUpdate,
    user: User = Depends(require_active_user),
    db: AsyncSession = Depends(get_db),
) -> CollectionResponse:
    result = await db.execute(select(Collection).where(Collection.id == collection_id))
    collection = result.scalar_one_or_none()
    if not collection or collection.user_id != user.id:
        raise HTTPException(status_code=404, detail="Collection not found")

    if payload.name is not None:
        collection.name = payload.name
    if payload.description is not None:
        collection.description = payload.description
    if payload.is_shared is not None:
        collection.is_shared = payload.is_shared
    collection.updated_at = utcnow()
    await db.commit()
    await db.refresh(collection)
    count_result = await db.execute(
        select(func.count())
        .select_from(CollectionBookmark)
        .join(Bookmark, Bookmark.id == CollectionBookmark.bookmark_id)
        .where(
            CollectionBookmark.collection_id == collection.id,
            Bookmark.user_id == user.id,
        )
    )
    return _to_response(collection, is_owner=True, bookmark_count=count_result.scalar_one())


@router.delete("/{collection_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_collection(
    collection_id: str,
    user: User = Depends(require_active_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    result = await db.execute(select(Collection).where(Collection.id == collection_id))
    collection = result.scalar_one_or_none()
    if not collection or collection.user_id != user.id:
        raise HTTPException(status_code=404, detail="Collection not found")
    await db.delete(collection)
    await db.commit()


@router.post("/{collection_id}/bookmarks/{bookmark_id}", status_code=status.HTTP_204_NO_CONTENT)
async def add_bookmark_to_collection(
    collection_id: str,
    bookmark_id: str,
    user: User = Depends(require_active_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    coll_result = await db.execute(select(Collection).where(Collection.id == collection_id))
    collection = coll_result.scalar_one_or_none()
    if not collection or collection.user_id != user.id:
        raise HTTPException(status_code=404, detail="Collection not found")

    bm_result = await db.execute(
        select(Bookmark)
        .options(selectinload(Bookmark.collections))
        .where(Bookmark.id == bookmark_id, Bookmark.user_id == user.id)
    )
    bookmark = bm_result.scalar_one_or_none()
    if not bookmark:
        raise HTTPException(status_code=404, detail="Bookmark not found")

    if collection not in bookmark.collections:
        bookmark.collections.append(collection)
        await db.commit()


@router.delete("/{collection_id}/bookmarks/{bookmark_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_bookmark_from_collection(
    collection_id: str,
    bookmark_id: str,
    user: User = Depends(require_active_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    bm_result = await db.execute(
        select(Bookmark)
        .options(selectinload(Bookmark.collections))
        .where(Bookmark.id == bookmark_id, Bookmark.user_id == user.id)
    )
    bookmark = bm_result.scalar_one_or_none()
    if not bookmark:
        raise HTTPException(status_code=404, detail="Bookmark not found")

    bookmark.collections = [c for c in bookmark.collections if c.id != collection_id]
    await db.commit()