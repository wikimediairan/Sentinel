import uuid
from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.security import utcnow
from app.database import Base, get_db
from app.dependencies import require_active_user, require_admin
from app.main import create_app
from app.models.user import User, UserRole, UserStatus

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture
async def db_engine():
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(db_engine) -> AsyncGenerator[AsyncSession, None]:
    factory = async_sessionmaker(db_engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        yield session


@pytest_asyncio.fixture
async def admin_user(db_session: AsyncSession) -> User:
    user = User(
        id=str(uuid.uuid4()),
        wikimedia_id=1001,
        username="AdminUser",
        role=UserRole.admin,
        status=UserStatus.active,
        created_at=utcnow(),
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def pending_user(db_session: AsyncSession) -> User:
    user = User(
        id=str(uuid.uuid4()),
        wikimedia_id=1003,
        username="PendingUser",
        role=UserRole.user,
        status=UserStatus.pending_approval,
        created_at=utcnow(),
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def active_user(db_session: AsyncSession) -> User:
    user = User(
        id=str(uuid.uuid4()),
        wikimedia_id=1002,
        username="Patroller",
        role=UserRole.user,
        status=UserStatus.active,
        created_at=utcnow(),
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


def _make_client(db_session: AsyncSession, auth_user: User):
    from app.dependencies import get_current_user

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: auth_user
    if auth_user.status == UserStatus.active:
        app.dependency_overrides[require_active_user] = lambda: auth_user
        if auth_user.role == UserRole.admin:
            app.dependency_overrides[require_admin] = lambda: auth_user
    return app


@pytest_asyncio.fixture
async def client(db_session: AsyncSession, admin_user: User):
    app = _make_client(db_session, admin_user)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def pending_client(db_session: AsyncSession, pending_user: User):
    app = _make_client(db_session, pending_user)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def user_client(db_session: AsyncSession, active_user: User):
    app = _make_client(db_session, active_user)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def admin_and_user_clients(db_session: AsyncSession, admin_user: User, active_user: User):
    """Admin client for moderation endpoints; user client shares the same DB session."""
    admin_app = _make_client(db_session, admin_user)
    user_app = _make_client(db_session, active_user)

    admin_transport = ASGITransport(app=admin_app)
    user_transport = ASGITransport(app=user_app)

    async with AsyncClient(transport=admin_transport, base_url="http://test") as admin_ac:
        async with AsyncClient(transport=user_transport, base_url="http://test") as user_ac:
            yield admin_ac, user_ac

    admin_app.dependency_overrides.clear()
    user_app.dependency_overrides.clear()