"""CPCB via data.gov.in adapter (nearest monitoring station with messy-data sanitization)."""

from __future__ import annotations

import math
from datetime import UTC, datetime

import httpx

from .base import ProviderPayload


def _haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlng / 2) ** 2
    )
    return 2 * r * math.asin(math.sqrt(a))


class CPCBProvider:
    name = "cpcb-datagovin"
    RESOURCE_URL = "https://api.data.gov.in/resource/3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69"

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    async def fetch(self, lat: float, lng: float) -> ProviderPayload:
        if not self.api_key:
            raise RuntimeError("DATA_GOV_IN_API_KEY not configured")
        params: dict[str, str | int | float] = {
            "api-key": self.api_key,
            "format": "json",
            "limit": 200,
            "filters[state]": "Delhi",
        }
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(self.RESOURCE_URL, params=params)
            resp.raise_for_status()
            return self.parse_nearest_station(resp.json(), lat, lng)

    @staticmethod
    def parse_nearest_station(data: dict, lat: float, lng: float) -> ProviderPayload:
        records = data.get("records") or []
        by_station: dict[str, dict[str, object]] = {}

        for row in records:
            station = str(row.get("station") or "").strip()
            pollutant_id = str(row.get("pollutant_id") or "").upper().strip()
            avg_val = row.get("avg_value")
            if not station or avg_val in (None, "", "NA", "N/A"):
                continue
            try:
                val = float(avg_val)
                s_lat = float(row.get("latitude") or 0)
                s_lng = float(row.get("longitude") or 0)
            except (TypeError, ValueError):
                continue

            if val < 0 or val > 2000:
                continue  # Reject impossible values

            entry = by_station.setdefault(
                station,
                {"lat": s_lat, "lng": s_lng, "pollutants": {}, "station": station},
            )
            entry["pollutants"][pollutant_id] = val  # type: ignore[index]

        candidates = [s for s in by_station.values() if "PM2.5" in s["pollutants"]]  # type: ignore[operator]
        if not candidates:
            raise ValueError("No valid CPCB PM2.5 stations in payload")

        nearest = min(
            candidates,
            key=lambda s: _haversine_km(lat, lng, float(s["lat"]), float(s["lng"])),  # type: ignore[arg-type]
        )
        pols: dict[str, float] = nearest["pollutants"]  # type: ignore[assignment]
        return ProviderPayload(
            source=f"cpcb ({nearest['station']})",
            observed_at=datetime.now(UTC),
            pm25=pols["PM2.5"],
            pm10=pols.get("PM10"),
            no2=pols.get("NO2"),
            o3=pols.get("OZONE"),
            so2=pols.get("SO2"),
        )
