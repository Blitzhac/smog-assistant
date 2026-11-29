"""Optional Google Air Quality API adapter (short-lived Redis cache ONLY until terms confirmed)."""

from __future__ import annotations

from datetime import UTC, datetime

import httpx

from .base import ProviderPayload


class GoogleAirQualityProvider:
    name = "google-air-quality"
    URL = "https://airquality.googleapis.com/v1/currentConditions:lookup"

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    async def fetch(self, lat: float, lng: float) -> ProviderPayload:
        if not self.api_key:
            raise RuntimeError("GOOGLE_AIR_QUALITY_API_KEY not configured")
        body = {
            "location": {"latitude": lat, "longitude": lng},
            "extraComputations": ["POLLUTANT_CONCENTRATION"],
        }
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(self.URL, params={"key": self.api_key}, json=body)
            resp.raise_for_status()
            data = resp.json()

        pols = {
            p.get("code"): float(p["concentration"]["value"])
            for p in data.get("pollutants", [])
            if p.get("concentration") and p["concentration"].get("value") is not None
        }
        if "pm25" not in pols:
            raise ValueError("Google Air Quality response missing pm25")

        return ProviderPayload(
            source="google-air-quality",
            observed_at=datetime.now(UTC),
            pm25=pols["pm25"],
            pm10=pols.get("pm10"),
            no2=pols.get("no2"),
            o3=pols.get("o3"),
            so2=pols.get("so2"),
        )
