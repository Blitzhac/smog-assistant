"""Open-Meteo Air Quality adapter (free for non-commercial dev, no API key required)."""

from __future__ import annotations

from datetime import UTC, datetime

import httpx

from .base import ProviderPayload


class OpenMeteoProvider:
    name = "open-meteo"
    BASE_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"

    async def fetch(self, lat: float, lng: float) -> ProviderPayload:
        params: dict[str, str | int | float] = {
            "latitude": f"{lat:.4f}",
            "longitude": f"{lng:.4f}",
            "current": "pm2_5,pm10,nitrogen_dioxide,ozone,sulphur_dioxide",
            "hourly": "pm2_5,pm10",
            "forecast_days": 3,
            "timezone": "Asia/Kolkata",
        }
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(self.BASE_URL, params=params)
            resp.raise_for_status()
            return self.parse_response(resp.json())

    @staticmethod
    def parse_response(data: dict) -> ProviderPayload:
        cur = data.get("current") or {}
        pm25 = cur.get("pm2_5")
        if pm25 is None:
            raise ValueError("Open-Meteo response missing current.pm2_5")

        hourly = data.get("hourly") or {}
        times = hourly.get("time") or []
        pm25_arr = hourly.get("pm2_5") or []
        pm10_arr = hourly.get("pm10") or []

        forecast: list[dict[str, object]] = []
        for idx, ts in enumerate(times[:72]):
            v25 = pm25_arr[idx] if idx < len(pm25_arr) else None
            if v25 is None:
                continue
            v10 = pm10_arr[idx] if idx < len(pm10_arr) else None
            hour_int = int(str(ts)[11:13]) if len(str(ts)) >= 13 else 0
            forecast.append({"time_iso": str(ts), "local_hour": hour_int, "pm25": float(v25), "pm10": float(v10) if v10 is not None else None})

        return ProviderPayload(
            source="open-meteo",
            observed_at=datetime.now(UTC),
            pm25=float(pm25),
            pm10=float(cur["pm10"]) if cur.get("pm10") is not None else None,
            no2=float(cur["nitrogen_dioxide"]) if cur.get("nitrogen_dioxide") is not None else None,
            o3=float(cur["ozone"]) if cur.get("ozone") is not None else None,
            so2=float(cur["sulphur_dioxide"]) if cur.get("sulphur_dioxide") is not None else None,
            hourly_forecast=forecast,
        )
