from collections.abc import AsyncIterator
from functools import lru_cache

from fastapi import HTTPException, status
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from no7_api.settings import get_settings

DATABASE_CONNECT_TIMEOUT_SECONDS = 5.0


def database_is_configured() -> bool:
    settings = get_settings()
    return all(
        (
            settings.database_host,
            settings.database_user,
            settings.database_password,
            settings.database_name,
        )
    )


def database_url() -> URL:
    settings = get_settings()
    if not database_is_configured():
        raise RuntimeError("database is not configured")
    return URL.create(
        "postgresql+asyncpg",
        username=settings.database_user,
        password=settings.database_password,
        host=settings.database_host,
        port=settings.database_port,
        database=settings.database_name,
    )


@lru_cache
def get_engine():
    return create_async_engine(
        database_url(),
        connect_args={"timeout": DATABASE_CONNECT_TIMEOUT_SECONDS},
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=5,
    )


@lru_cache
def get_session_factory() -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(get_engine(), expire_on_commit=False)


async def get_db_session() -> AsyncIterator[AsyncSession]:
    if not database_is_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="database_not_configured",
        )
    factory = get_session_factory()
    async with factory() as session:
        yield session
