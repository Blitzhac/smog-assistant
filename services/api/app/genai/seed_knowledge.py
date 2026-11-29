"""Embed curated WHO/CPCB/ICMR/CAQM chunks with Gemini and upsert into Postgres pgvector."""

from __future__ import annotations

import asyncio
from datetime import date

from sqlalchemy import text

from ..config import get_settings
from ..db import AsyncSessionLocal
from .knowledge_seed import CURATED_GUIDELINES
from .vector_store import embed_text_sync, to_pgvector_literal

PUBLISHED_DATES: dict[str, date] = {
    "who-2021-pm25": date(2021, 9, 22),
    "cpcb-aqi-scale": date(2014, 10, 17),
    "icmr-masks-children": date(2023, 11, 1),
    "caqm-grap-delhi": date(2024, 9, 17),
    "who-indoor-lowcost": date(2021, 9, 22),
}


async def seed() -> None:
    settings = get_settings()
    api_key = settings.get_secret("GEMINI_API_KEY")
    if not api_key:
        raise SystemExit("GEMINI_API_KEY is not configured. Run scripts/setup_secrets.py first.")

    async with AsyncSessionLocal() as session, session.begin():
            for chunk in CURATED_GUIDELINES:
                embed_input = f"{chunk['source']} ({chunk['audience']}): {chunk['text']}"
                vec = await asyncio.to_thread(
                    embed_text_sync,
                    embed_input,
                    api_key,
                    settings.gemini_embed_model,
                )
                await session.execute(
                    text(
                        "INSERT INTO knowledge_chunks (id, source, audience, content, embedding, published_date) "
                        "VALUES (:id, :source, :audience, :content, CAST(:vec AS vector), :pub_date) "
                        "ON CONFLICT (id) DO UPDATE SET "
                        "source = EXCLUDED.source, audience = EXCLUDED.audience, "
                        "content = EXCLUDED.content, embedding = EXCLUDED.embedding, "
                        "published_date = EXCLUDED.published_date"
                    ),
                    {
                        "id": chunk["id"],
                        "source": chunk["source"],
                        "audience": chunk["audience"],
                        "content": chunk["text"],
                        "vec": to_pgvector_literal(vec),
                        "pub_date": PUBLISHED_DATES.get(chunk["id"], date.today()),
                    },
                )
                print(f"[OK] Embedded & upserted: {chunk['id']} ({chunk['source']})")


if __name__ == "__main__":
    asyncio.run(seed())