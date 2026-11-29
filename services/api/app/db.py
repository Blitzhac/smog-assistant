"""Async SQLAlchemy engine and Postgres Row-Level Security (RLS) session helper."""

from __future__ import annotations

from collections.abc import AsyncGenerator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from .config import get_settings

settings = get_settings()

engine = create_async_engine(
    settings.database_url,
    echo=False,
    pool_pre_ping=True,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session


async def set_rls_user_context(session: AsyncSession, firebase_uid: str) -> None:
    """Drop to non-superuser role and set session-local user ID so Postgres enforces RLS."""
    await session.execute(text("SET LOCAL ROLE vayu_app"))
    await session.execute(
        text("SELECT set_config('app.current_user_id', :uid, true)"),
        {"uid": firebase_uid},
    )
