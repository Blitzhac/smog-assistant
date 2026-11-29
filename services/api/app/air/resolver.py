"""Multi-source air data resolver with H3 caching, circuit breaker, quality checks, and usage tracking."""

from __future__ import annotations

import logging
import time
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import text
from vayu_engine.aqi import calculate_indian_aqi, who_pm25_ratio

from .h3_utils import snap_to_h3_cell
from .models import ForecastPoint, Reading
from .providers.base import AirProvider, ProviderPayload

logger = logging.getLogger(__name__)

STALE_THRESHOLD_MINUTES = 180
MAX_VALID_PM25 = 1500.0
CIRCUIT_FAILURE_LIMIT = 3
CIRCUIT_COOLDOWN_SECONDS = 300


class SimpleCircuitBreaker:
    def __init__(self) -> None:
        self._failures: dict[str, int] = {}
        self._open_until: dict[str, float] = {}

    def is_open(self, provider_name: str) -> bool:
        until = self._open_until.get(provider_name, 0.0)
        return time.time() < until

    def record_success(self, provider_name: str) -> None:
        self._failures[provider_name] = 0
        self._open_until.pop(provider_name, None)

    def record_failure(self, provider_name: str) -> None:
        count = self._failures.get(provider_name, 0) + 1
        self._failures[provider_name] = count
        if count >= CIRCUIT_FAILURE_LIMIT:
            self._open_until[provider_name] = time.time() + CIRCUIT_COOLDOWN_SECONDS
            logger.warning("Circuit opened for provider %s for %ss", provider_name, CIRCUIT_COOLDOWN_SECONDS)


class AirDataResolver:
    def __init__(
        self,
        providers: list[AirProvider],
        redis_client: Any | None = None,
        cache_ttl_seconds: int = 2400,
        session_factory: Any | None = None,
    ) -> None:
        self.providers = providers
        self.redis = redis_client
        self.cache_ttl_seconds = cache_ttl_seconds
        self.session_factory = session_factory
        self.breaker = SimpleCircuitBreaker()
        self._memory_cache: dict[str, tuple[float, Reading]] = {}
        self.upstream_call_counts: dict[str, int] = {}

    async def _record_api_usage(self, provider_name: str, h3_cell: str, http_status: int) -> None:
        if self.session_factory is None:
            return
        try:
            async with self.session_factory() as session,session.begin():
                    await session.execute(
                        text(
                            "INSERT INTO api_usage (provider, h3_cell, http_status) "
                            "VALUES (:provider, :h3_cell, :http_status)"
                        ),
                        {"provider": provider_name, "h3_cell": h3_cell, "http_status": http_status},
                    )
        except Exception as exc:
            logger.warning("Failed to record api_usage: %s", exc)

    async def _persist_reading(self, reading: Reading) -> None:
        # Roadmap rule: keep Google Air Quality data in short-lived cache only until terms are confirmed
        if self.session_factory is None or reading.source.startswith("google-air-quality"):
            return
        try:
            async with self.session_factory() as session,session.begin():
                    await session.execute(
                        text(
                            "INSERT INTO air_readings (h3_cell, observed_at, source, pm25, pm10, aqi) "
                            "VALUES (:h3_cell, :observed_at, :source, :pm25, :pm10, :aqi) "
                            "ON CONFLICT (h3_cell, observed_at, source) DO NOTHING"
                        ),
                        {
                            "h3_cell": reading.h3_cell,
                            "observed_at": reading.observed_at,
                            "source": reading.source,
                            "pm25": reading.pm25,
                            "pm10": reading.pm10,
                            "aqi": reading.aqi,
                        },
                    )
        except Exception as exc:
            logger.warning("Failed to persist air_reading: %s", exc)

    def _validate_payload(self, payload: ProviderPayload) -> None:
        if payload.pm25 < 0 or payload.pm25 > MAX_VALID_PM25:
            raise ValueError(f"Impossible PM2.5 value from {payload.source}: {payload.pm25}")

    async def _cache_get(self, key: str) -> Reading | None:
        if self.redis is not None:
            try:
                raw = await self.redis.get(key)
                if raw:
                    r = Reading.model_validate_json(raw)
                    r.cached = True
                    return r
            except Exception as exc:
                logger.warning("Redis cache read failed, using memory cache: %s", exc)

        hit = self._memory_cache.get(key)
        if hit and time.time() < hit[0]:
            r = hit[1].model_copy(update={"cached": True})
            return r
        return None

    async def _cache_set(self, key: str, reading: Reading) -> None:
        self._memory_cache[key] = (time.time() + self.cache_ttl_seconds, reading)
        if self.redis is not None:
            try:
                await self.redis.setex(key, self.cache_ttl_seconds, reading.model_dump_json())
            except Exception as exc:
                logger.warning("Redis cache write failed: %s", exc)

    async def get_air(self, lat: float, lng: float, region_code: str = "delhi_ncr") -> Reading:
        cell, c_lat, c_lng = snap_to_h3_cell(lat, lng)
        cache_key = f"vayu:air:v1:{cell}"

        cached = await self._cache_get(cache_key)
        if cached is not None:
            return cached

        primary_payload: ProviderPayload | None = None
        secondary_pm25: float | None = None
        errors: list[str] = []

        for provider in self.providers:
            if self.breaker.is_open(provider.name):
                continue
            try:
                self.upstream_call_counts[provider.name] = self.upstream_call_counts.get(provider.name, 0) + 1
                payload = await provider.fetch(c_lat, c_lng)
                self._validate_payload(payload)
                self.breaker.record_success(provider.name)
                await self._record_api_usage(provider.name, cell, 200)

                if primary_payload is None:
                    primary_payload = payload
                else:
                    # Optional cross-check with second source for disagreement detection
                    secondary_pm25 = payload.pm25
                    if not primary_payload.hourly_forecast and payload.hourly_forecast:
                        primary_payload.hourly_forecast = payload.hourly_forecast
                    break
            except Exception as exc:
                self.breaker.record_failure(provider.name)
                await self._record_api_usage(provider.name, cell, 502)
                errors.append(f"{provider.name}: {exc}")

        if primary_payload is None:
            raise RuntimeError(f"All air quality providers failed for cell {cell}: {'; '.join(errors)}")

        age_minutes = max(
            0,
            int((datetime.now(UTC) - primary_payload.observed_at).total_seconds() // 60),
        )
        disagreement = False
        if secondary_pm25 is not None and primary_payload.pm25 > 0:
            diff_ratio = abs(primary_payload.pm25 - secondary_pm25) / max(primary_payload.pm25, secondary_pm25)
            disagreement = diff_ratio > 0.45

        aqi, cat, dom = calculate_indian_aqi(
            pm25=primary_payload.pm25,
            pm10=primary_payload.pm10,
            no2=primary_payload.no2,
            o3=primary_payload.o3,
            so2=primary_payload.so2,
        )

        forecast_pts: list[ForecastPoint] = []
        for item in primary_payload.hourly_forecast[:72]:
            f_pm25 = float(item["pm25"])
            f_pm10 = float(item["pm10"]) if item.get("pm10") is not None else None
            f_aqi, _, _ = calculate_indian_aqi(pm25=f_pm25, pm10=f_pm10)
            forecast_pts.append(
                ForecastPoint(
                    time_iso=str(item["time_iso"]),
                    local_hour=int(item["local_hour"]),
                    pm25=f_pm25,
                    pm10=f_pm10,
                    aqi=f_aqi,
                )
            )

        reading = Reading(
            h3_cell=cell,
            cell_lat=c_lat,
            cell_lng=c_lng,
            region_code=region_code,
            pm25=round(primary_payload.pm25, 1),
            pm10=round(primary_payload.pm10, 1) if primary_payload.pm10 is not None else None,
            no2=round(primary_payload.no2, 1) if primary_payload.no2 is not None else None,
            o3=round(primary_payload.o3, 1) if primary_payload.o3 is not None else None,
            so2=round(primary_payload.so2, 1) if primary_payload.so2 is not None else None,
            aqi=aqi,
            category=cat.value,
            dominant_pollutant=dom,
            who_pm25_ratio=who_pm25_ratio(primary_payload.pm25),
            source=primary_payload.source,
            observed_at=primary_payload.observed_at,
            age_minutes=age_minutes,
            is_stale=age_minutes > STALE_THRESHOLD_MINUTES,
            disagreement_flag=disagreement,
            forecast_72h=forecast_pts,
            cached=False,
        )
        await self._cache_set(cache_key, reading)
        await self._persist_reading(reading)
        return reading
