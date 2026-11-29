from __future__ import annotations

import redis.asyncio as redis
from fastapi import APIRouter, Depends, HTTPException, Query

from ..air.models import Reading
from ..air.providers.base import AirProvider
from ..air.providers.cpcb import CPCBProvider
from ..air.providers.google_aq import GoogleAirQualityProvider
from ..air.providers.open_meteo import OpenMeteoProvider
from ..air.resolver import AirDataResolver
from ..config import Settings, get_settings
from ..db import AsyncSessionLocal

router = APIRouter(prefix="/v1", tags=["air"])

_resolver_singleton: AirDataResolver | None = None


def get_resolver(settings: Settings = Depends(get_settings)) -> AirDataResolver:
    global _resolver_singleton
    if _resolver_singleton is None:
        providers: list[AirProvider] = []
        cpcb_key = settings.get_secret("DATA_GOV_IN_API_KEY")
        if cpcb_key:
            providers.append(CPCBProvider(cpcb_key))
        # Open-Meteo is always available with zero key (and provides 72h forecast)
        providers.append(OpenMeteoProvider())
        google_key = settings.get_secret("GOOGLE_AIR_QUALITY_API_KEY")
        if google_key:
            providers.append(GoogleAirQualityProvider(google_key))

        redis_client = redis.from_url(settings.redis_url, decode_responses=True)
        _resolver_singleton = AirDataResolver(
            providers=providers,
            redis_client=redis_client,
            cache_ttl_seconds=settings.air_cache_ttl_seconds,
            session_factory=AsyncSessionLocal,
        )
    return _resolver_singleton


@router.get("/air", response_model=Reading)
async def get_air_quality(
    lat: float = Query(28.6315, ge=-90.0, le=90.0),
    lng: float = Query(77.2167, ge=-180.0, le=180.0),
    region_code: str = Query("delhi_ncr"),
    resolver: AirDataResolver = Depends(get_resolver),
) -> Reading:
    try:
        return await resolver.get_air(lat=lat, lng=lng, region_code=region_code)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc