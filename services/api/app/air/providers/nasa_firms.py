"""NASA FIRMS fire hotspot counter for North India stubble-burning context."""

from __future__ import annotations

import csv
import io

import httpx


class NASAFirmsProvider:
    BASE_URL = "https://firms.modaps.eosdis.nasa.gov/api/area/csv"
    # Bounding box covering Punjab, Haryana, Western UP, and Delhi NCR (W,S,E,N)
    NORTH_INDIA_BBOX = "73.8,28.0,78.5,32.5"

    def __init__(self, map_key: str) -> None:
        self.map_key = map_key

    async def count_recent_hotspots(self, days: int = 1) -> int:
        if not self.map_key:
            return 0
        url = f"{self.BASE_URL}/{self.map_key}/VIIRS_SNPP_NRT/{self.NORTH_INDIA_BBOX}/{days}"
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            reader = csv.DictReader(io.StringIO(resp.text))
            return sum(1 for _ in reader)
