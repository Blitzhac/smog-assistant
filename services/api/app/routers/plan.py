from __future__ import annotations

import hashlib
import json
import logging
from datetime import date

import redis.asyncio as redis
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from vayu_engine.models import (
    AirReading,
    CommuteMode,
    CookingFuel,
    ForecastSlot,
    HouseholdProfile,
    MaskType,
)
from vayu_engine.recommender import build_daily_plan

from ..air.h3_utils import snap_to_h3_cell
from ..air.resolver import AirDataResolver
from ..config import Settings, get_settings
from ..security import AuthenticatedUser, get_current_user
from .air import get_resolver

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/v1", tags=["plan"])

_redis_client: redis.Redis | None = None


def _get_redis(settings: Settings) -> redis.Redis:
    global _redis_client
    if _redis_client is None:
        _redis_client = redis.from_url(settings.redis_url, decode_responses=True)
    return _redis_client


class ProfileInput(BaseModel):
    region_code: str = "delhi_ncr"
    has_children: bool = False
    has_elderly: bool = False
    has_respiratory_condition: bool = False
    has_purifier: bool = False
    cooking_fuel: CookingFuel = CookingFuel.LPG
    commute_mode: CommuteMode = CommuteMode.CAR_PETROL
    commute_km_roundtrip: float = Field(default=16.0, ge=0.0, le=200.0)
    hours_outdoors: float = Field(default=2.0, ge=0.0, le=24.0)
    mask_type: MaskType = MaskType.NONE
    window_ventilation_open: bool = True


class PlanRequest(BaseModel):
    lat: float = Field(28.6315, ge=-90.0, le=90.0)
    lng: float = Field(77.2167, ge=-180.0, le=180.0)
    profile: ProfileInput = ProfileInput()
    commute_km_roundtrip: float = Field(default=16.0, ge=0.0, le=200.0)
    hours_outdoors: float = Field(default=2.0, ge=0.0, le=24.0)


@router.post("/plan")
async def create_daily_plan(
    req: PlanRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    resolver: AirDataResolver = Depends(get_resolver),
    settings: Settings = Depends(get_settings),
) -> dict:
    h3_cell, _, _ = snap_to_h3_cell(req.lat, req.lng)
    profile_hash = hashlib.sha256(
        json.dumps(req.profile.model_dump(mode="json"), sort_keys=True).encode("utf-8")
    ).hexdigest()[:12]
    cache_key = f"vayu:plan:v1:{h3_cell}:{profile_hash}:{date.today().isoformat()}"

    try:
        cached_raw = await _get_redis(settings).get(cache_key)
        if cached_raw:
            payload = json.loads(cached_raw)
            payload["cached"] = True
            return payload
    except Exception as exc:
        logger.warning("Plan cache read skipped: %s", exc)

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
        disagreement_flag=reading_dto.disagreement_flag,
    )
    forecast_slots = [
        ForecastSlot(pt.time_iso, pt.local_hour, pt.pm25, pt.aqi) for pt in reading_dto.forecast_72h
    ]
    profile = HouseholdProfile(**req.profile.model_dump())
    plan = build_daily_plan(engine_reading, profile, forecast=forecast_slots)

    response_payload = {
        "h3_cell": reading_dto.h3_cell,
        "cached": reading_dto.cached,
        "plan": plan.to_dict(),
    }
    try:
        await _get_redis(settings).setex(
            cache_key,
            settings.air_cache_ttl_seconds,
            json.dumps(response_payload),
        )
    except Exception as exc:
        logger.warning("Plan cache write skipped: %s", exc)

    return response_payload