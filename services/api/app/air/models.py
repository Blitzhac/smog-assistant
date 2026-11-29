from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class ForecastPoint(BaseModel):
    time_iso: str
    local_hour: int
    pm25: float
    pm10: float | None = None
    aqi: int


class Reading(BaseModel):
    h3_cell: str
    cell_lat: float
    cell_lng: float
    region_code: str = "delhi_ncr"
    pm25: float
    pm10: float | None = None
    no2: float | None = None
    o3: float | None = None
    so2: float | None = None
    aqi: int
    category: str
    dominant_pollutant: str
    who_pm25_ratio: float
    source: str
    observed_at: datetime
    age_minutes: int = Field(ge=0)
    is_stale: bool = False
    disagreement_flag: bool = False
    nearby_fire_hotspots: int = 0
    forecast_72h: list[ForecastPoint] = Field(default_factory=list)
    cached: bool = False
