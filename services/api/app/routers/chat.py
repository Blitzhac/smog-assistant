from __future__ import annotations

import logging
from datetime import date

import redis.asyncio as redis
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from vayu_engine.models import AirReading, ForecastSlot, HouseholdProfile
from vayu_engine.recommender import build_daily_plan
from vayu_engine.safety import strip_pii

from ..air.resolver import AirDataResolver
from ..config import Settings, get_settings
from ..db import AsyncSessionLocal
from ..genai.assistant import GroundedAirAssistant
from ..genai.vector_store import PgVectorStore
from ..security import AuthenticatedUser, get_current_user
from .air import get_resolver
from .plan import ProfileInput

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/v1", tags=["chat"])

_redis_client: redis.Redis | None = None


def _get_redis(settings: Settings) -> redis.Redis:
    global _redis_client
    if _redis_client is None:
        _redis_client = redis.from_url(settings.redis_url, decode_responses=True)
    return _redis_client


async def _enforce_daily_quota(uid: str, settings: Settings) -> int:
    """Increment per-user daily chat counter in Redis; block with 429 above quota."""
    key = f"vayu:quota:chat:{uid}:{date.today().isoformat()}"
    try:
        r = _get_redis(settings)
        count = await r.incr(key)
        if count == 1:
            await r.expire(key, 86400)
        if count > settings.daily_chat_quota_per_user:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Daily chat limit ({settings.daily_chat_quota_per_user}) reached. Resets tomorrow.",
            )
        return max(0, settings.daily_chat_quota_per_user - count)
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("Redis quota check skipped: %s", exc)
        return settings.daily_chat_quota_per_user


def _trace_langfuse(settings: Settings, question: str, reply: object) -> None:
    pub = settings.get_secret("LANGFUSE_PUBLIC_KEY")
    sec = settings.get_secret("LANGFUSE_SECRET_KEY")
    if not (pub and sec):
        return
    try:
        from langfuse import Langfuse  # type: ignore

        lf = Langfuse(public_key=pub, secret_key=sec)
        trace_input = {
            "question": strip_pii(question),
            "context": getattr(reply, "anonymized_context", ""),
        }
        trace_output = {
            "answer": getattr(reply, "answer", ""),
            "used_gemini": getattr(reply, "used_gemini", False),
            "emergency_triggered": getattr(reply, "emergency_triggered", False),
            "citations": getattr(reply, "citations", []),
        }
        if hasattr(lf, "start_as_current_span"):
            with lf.start_as_current_span(name="vayu-chat", input=trace_input) as span:
                span.update(output=trace_output)
        elif hasattr(lf, "trace"):
            lf.trace(name="vayu-chat", input=trace_input, output=trace_output)
        lf.flush()
    except Exception as exc:
        logger.warning("Langfuse trace skipped: %s", exc)


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=600)
    lat: float = Field(28.6315, ge=-90.0, le=90.0)
    lng: float = Field(77.2167, ge=-180.0, le=180.0)
    profile: ProfileInput = ProfileInput()


@router.post("/chat")
async def chat_with_assistant(
    req: ChatRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    resolver: AirDataResolver = Depends(get_resolver),
    settings: Settings = Depends(get_settings),
) -> dict:
    remaining_quota = await _enforce_daily_quota(user.uid, settings)

    reading_dto = await resolver.get_air(lat=req.lat, lng=req.lng, region_code=req.profile.region_code)
    engine_reading = AirReading(
        region_code=req.profile.region_code,
        h3_cell=reading_dto.h3_cell,
        pm25=reading_dto.pm25,
        pm10=reading_dto.pm10,
        no2=reading_dto.no2,
        o3=reading_dto.o3,
        so2=reading_dto.so2,
        source=reading_dto.source,
        age_minutes=reading_dto.age_minutes,
        is_stale=reading_dto.is_stale,
    )
    forecast_slots = [
        ForecastSlot(pt.time_iso, pt.local_hour, pt.pm25, pt.aqi) for pt in reading_dto.forecast_72h
    ]
    profile = HouseholdProfile(**req.profile.model_dump())
    plan = build_daily_plan(engine_reading, profile, forecast=forecast_slots)

    vector_store = PgVectorStore(
        session_factory=AsyncSessionLocal,
        api_key=settings.get_secret("GEMINI_API_KEY"),
        embed_model=settings.gemini_embed_model,
    )
    assistant = GroundedAirAssistant(settings=settings, vector_store=vector_store)
    reply = await assistant.answer_question(req.question, plan, profile)

    _trace_langfuse(settings, req.question, reply)

    return {
        "answer": reply.answer,
        "citations": reply.citations,
        "emergency_triggered": reply.emergency_triggered,
        "used_gemini": reply.used_gemini,
        "anonymized_context": reply.anonymized_context,
        "ungrounded_numbers_flagged": reply.ungrounded_numbers_flagged,
        "remaining_daily_quota": remaining_quota,
        "disclaimer": "Informational air-quality assistant only; not medical advice.",
    }