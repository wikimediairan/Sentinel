from collections.abc import AsyncGenerator

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import get_settings

settings = get_settings()

# ToolsDB (and its proxy) close idle connections well before an hour. Recycle
# aggressively so pooled connections are not reused after the server drops them.
DB_POOL_RECYCLE_SECONDS = settings.db_pool_recycle_seconds

engine = create_async_engine(
    settings.database_url,
    echo=False,
    pool_pre_ping=True,
    pool_recycle=DB_POOL_RECYCLE_SECONDS,
    pool_reset_on_return="rollback",
)
async_session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


@event.listens_for(engine.sync_engine, "handle_error")
def _invalidate_dead_connections(context) -> None:
    """Treat aiomysql/uvloop stale sockets as disconnects so the pool can recover."""
    exc = context.original_exception
    is_stale_transport = isinstance(exc, RuntimeError) and "TCPTransport closed" in str(exc)
    if context.is_disconnect or is_stale_transport:
        connection = context.connection
        if connection is not None:
            connection.invalidate()


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_factory() as session:
        yield session