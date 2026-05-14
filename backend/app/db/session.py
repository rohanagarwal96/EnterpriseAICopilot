"""Async SQLAlchemy engine and session factory."""
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings


def _async_url(db_url: str) -> str:
    """Convert postgresql:// to postgresql+asyncpg:// for the async driver."""
    return db_url.replace("postgresql://", "postgresql+asyncpg://", 1)


_settings = get_settings()
engine = create_async_engine(_async_url(_settings.database_url), pool_pre_ping=True)
AsyncSessionLocal: async_sessionmaker[AsyncSession] = async_sessionmaker(
    engine, expire_on_commit=False
)
