from __future__ import annotations

import asyncio
import os

from sqlalchemy.ext.asyncio import create_async_engine

from alembic import context

config = context.config


def run_migrations_online() -> None:
    db_url = os.getenv("DATABASE_URL", config.get_main_option("sqlalchemy.url"))

    async def _run() -> None:
        connectable = create_async_engine(db_url)
        async with connectable.connect() as conn:
            await conn.run_sync(
                lambda sync_conn: (
                    context.configure(connection=sync_conn, target_metadata=None),
                    context.run_migrations(),
                )
            )
            await conn.commit()
        await connectable.dispose()

    asyncio.run(_run())


run_migrations_online()
