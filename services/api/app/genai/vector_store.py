"""Swappable VectorStore interface: pgvector first, Qdrant drop-in later."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Any, Protocol

from sqlalchemy import text

from .knowledge_seed import CURATED_GUIDELINES

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class GuidelineHit:
    id: str
    source: str
    text: str
    score: float


class VectorStore(Protocol):
    async def search(self, query: str, top_k: int = 3) -> list[GuidelineHit]:
        ...


def embed_text_sync(content: str, api_key: str, model: str = "gemini-embedding-001") -> list[float]:
    """Generate a 768-dim embedding vector via the google-genai SDK."""
    from google import genai  # type: ignore
    from google.genai import types  # type: ignore

    client = genai.Client(api_key=api_key)
    resp = client.models.embed_content(
        model=model,
        contents=content,
        config=types.EmbedContentConfig(output_dimensionality=768),
    )
    if not resp.embeddings or not resp.embeddings[0].values:
        raise RuntimeError("Gemini embedding response returned no vector values.")
    return [float(v) for v in resp.embeddings[0].values]


def to_pgvector_literal(values: list[float]) -> str:
    return "[" + ",".join(f"{v:.6f}" for v in values) + "]"


class InMemoryKeywordVectorStore:
    """Zero-dependency fallback store (and unit test double) behind the same VectorStore protocol."""

    async def search(self, query: str, top_k: int = 3) -> list[GuidelineHit]:
        q_tokens = {w.lower().strip("?.,!") for w in query.split() if len(w) > 2}
        scored: list[GuidelineHit] = []
        for doc in CURATED_GUIDELINES:
            text_tokens = {w.lower().strip("?.,!()") for w in (doc["text"] + " " + doc["source"]).split()}
            overlap = len(q_tokens & text_tokens)
            if overlap > 0:
                scored.append(
                    GuidelineHit(
                        id=doc["id"],
                        source=doc["source"],
                        text=doc["text"],
                        score=round(overlap / max(1, len(q_tokens)), 3),
                    )
                )
        scored.sort(key=lambda h: h.score, reverse=True)
        return scored[:top_k] if scored else [
            GuidelineHit(
                id=CURATED_GUIDELINES[0]["id"],
                source=CURATED_GUIDELINES[0]["source"],
                text=CURATED_GUIDELINES[0]["text"],
                score=0.1,
            )
        ]


class PgVectorStore:
    """PostgreSQL + pgvector cosine-similarity retrieval adapter."""

    def __init__(
        self,
        session_factory: Any,
        api_key: str | None,
        embed_model: str = "gemini-embedding-001",
    ) -> None:
        self.session_factory = session_factory
        self.api_key = api_key
        self.embed_model = embed_model
        self._fallback = InMemoryKeywordVectorStore()

    async def search(self, query: str, top_k: int = 3) -> list[GuidelineHit]:
        if not self.api_key:
            return await self._fallback.search(query, top_k=top_k)

        try:
            vec = await asyncio.to_thread(embed_text_sync, query, self.api_key, self.embed_model)
            vec_literal = to_pgvector_literal(vec)

            async with self.session_factory() as session:
                rows = (
                    await session.execute(
                        text(
                            "SELECT id, source, content, "
                            "1 - (embedding <=> CAST(:vec AS vector)) AS score "
                            "FROM knowledge_chunks "
                            "WHERE embedding IS NOT NULL "
                            "ORDER BY embedding <=> CAST(:vec AS vector) "
                            "LIMIT :top_k"
                        ),
                        {"vec": vec_literal, "top_k": top_k},
                    )
                ).mappings().all()

            if not rows:
                return await self._fallback.search(query, top_k=top_k)

            return [
                GuidelineHit(
                    id=str(r["id"]),
                    source=str(r["source"]),
                    text=str(r["content"]),
                    score=round(float(r["score"]), 4),
                )
                for r in rows
            ]
        except Exception as exc:
            logger.warning("pgvector search failed, falling back to keyword store: %s", exc)
            return await self._fallback.search(query, top_k=top_k)
