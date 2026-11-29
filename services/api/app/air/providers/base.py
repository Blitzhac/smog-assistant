from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol


@dataclass
class ProviderPayload:
    source: str
    observed_at: datetime
    pm25: float
    pm10: float | None = None
    no2: float | None = None
    o3: float | None = None
    so2: float | None = None
    hourly_forecast: list[dict[str, Any]] = field(default_factory=list)


class AirProvider(Protocol):
    name: str

    async def fetch(self, lat: float, lng: float) -> ProviderPayload:
        ...
