from fastapi import APIRouter, Cookie, Depends, HTTPException, Query, Response
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.security import encrypt_token, generate_state_token, utcnow
from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User, UserRole, UserStatus
from app.schemas.user import PendingStatusResponse, UserPublic
from app.services.oauth import (
    OAuthError,
    build_authorization_url,
    exchange_code_for_token,
    fetch_identity,
    generate_pkce_pair,
)
from app.services.session import SESSION_COOKIE, create_session, delete_session, pop_oauth_state, store_oauth_state

router = APIRouter()


@router.post("/oauth/start")
async def oauth_start() -> dict:
    settings = get_settings()
    if not settings.wikimedia_oauth_client_id:
        raise HTTPException(status_code=503, detail="OAuth not configured")

    state = generate_state_token()
    code_verifier, code_challenge = generate_pkce_pair()
    await store_oauth_state(state, {"code_verifier": code_verifier})
    return {
        "authorization_url": build_authorization_url(state, code_challenge=code_challenge),
        "state": state,
    }


@router.get("/oauth/callback")
async def oauth_callback(
    code: str = Query(...),
    state: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> RedirectResponse:
    settings = get_settings()
    stored = await pop_oauth_state(state)
    if stored is None:
        raise HTTPException(status_code=400, detail="Invalid or expired OAuth state")

    code_verifier = stored.get("code_verifier")
    try:
        token_data = await exchange_code_for_token(code, code_verifier=code_verifier)
    except OAuthError as exc:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "oauth_token_exchange_failed",
                "message": str(exc),
                "meta_response": exc.body,
            },
        ) from exc
    access_token = token_data.get("access_token", "")
    try:
        identity = await fetch_identity(access_token)
    except OAuthError as exc:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "oauth_identity_failed",
                "message": str(exc),
                "meta_response": exc.body,
            },
        ) from exc

    wikimedia_id = identity.get("id")
    username = identity.get("name")
    if not wikimedia_id or not username:
        raise HTTPException(status_code=400, detail="Could not fetch Wikimedia identity")

    result = await db.execute(select(User).where(User.wikimedia_id == wikimedia_id))
    user = result.scalar_one_or_none()

    if user is None:
        is_initial_admin = (
            settings.initial_admin_username
            and username.lower() == settings.initial_admin_username.lower()
        )
        user = User(
            wikimedia_id=wikimedia_id,
            username=username,
            email=identity.get("email"),
            wiki_url=settings.default_wiki_url,
            role=UserRole.admin if is_initial_admin else UserRole.user,
            status=UserStatus.active if is_initial_admin else UserStatus.pending_approval,
            oauth_access_token=encrypt_token(access_token),
            oauth_refresh_token=encrypt_token(token_data.get("refresh_token", "") or ""),
            approved_at=utcnow() if is_initial_admin else None,
            last_login=utcnow(), 
        )
        db.add(user)
    else:
        user.oauth_access_token = encrypt_token(access_token)
        if token_data.get("refresh_token"):
            user.oauth_refresh_token = encrypt_token(token_data["refresh_token"])
        user.last_login = utcnow()

    await db.commit()
    await db.refresh(user)

    session_id = await create_session(user.id)
    response = RedirectResponse(url=settings.frontend_url, status_code=302)
    response.set_cookie(
        key=SESSION_COOKIE,
        value=session_id,
        httponly=True,
        samesite="lax",
        path="/",
        max_age=settings.session_ttl_seconds,
    )
    return response


@router.post("/logout")
async def logout(
    response: Response,
    session_id: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> dict:
    if session_id:
        await delete_session(session_id)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"status": "ok"}


@router.get("/me", response_model=UserPublic)
async def me(user: User = Depends(get_current_user)) -> User:
    return user


@router.get("/pending-status", response_model=PendingStatusResponse)
async def pending_status(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PendingStatusResponse:
    if user.status != UserStatus.pending_approval:
        return PendingStatusResponse(
            status=user.status,
            pending_count=0,
            queue_position=None,
        )

    result = await db.execute(
        select(User.id)
        .where(User.status == UserStatus.pending_approval)
        .order_by(User.created_at.asc())
    )
    pending_ids = list(result.scalars().all())
    position = pending_ids.index(user.id) + 1 if user.id in pending_ids else None
    return PendingStatusResponse(
        status=user.status,
        pending_count=len(pending_ids),
        queue_position=position,
    )